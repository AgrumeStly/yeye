"""从T2二维折角生成外入、切弯、外出的圆弧候选，不强制沿道路中线。

几何沿用T2的入／出射线及法向偏置，移除桌面NumPy/OpenCV依赖。
单位均为现有投影代理单位，30半径／5偏置／14轮距是待实跑细调参数，
不能称全图厘米标定或已经证明车辆包络不触线。只在当前边界有支持时调用。
"""
import math

RACING_RADIUS = 30.0
RACING_OUTSET = 5.0
RACING_TRACK = 14.0  # 名义控制轮距代理量；未归档实测，不当作硬件尺寸事实。
JOINT_OUTSET = 2.0  # 两弯共用的外偏；首弯 v9 为 5，视频出弯已偏近外侧黑边。
JOINT_CLEARANCE = 21.0  # 名义线路到边界的最小代理距离，给车身半对角和跟踪误差留量。
FIRST_BODY_LENGTH_CM = 19.5
FIRST_BODY_WIDTH_CM = 19.5
FIRST_MARGIN_CM = 2.0


def centered_first_radius(front_to_axle_cm):
    """检验50cm净宽直角模型内的车身扫掠，每1°取样（最大弧长步长约0.53cm）。

    局部x右、z前，右内角在(25,-25)。轴位未量时对整个车长范围取保守包络，
    两端各按一个整车长计算。返回通过模型的首个半径，实际轮迹仍需实车核对。
    """
    half_width = FIRST_BODY_WIDTH_CM / 2 + FIRST_MARGIN_CM
    front = (FIRST_BODY_LENGTH_CM if front_to_axle_cm is None else front_to_axle_cm) + FIRST_MARGIN_CM
    rear = (FIRST_BODY_LENGTH_CM if front_to_axle_cm is None else FIRST_BODY_LENGTH_CM - front_to_axle_cm) + FIRST_MARGIN_CM
    body = ((-half_width, -rear), (half_width, -rear), (half_width, front), (-half_width, front))
    for radius in (30.0, 25.0, 20.0, 15.0):
        fits = True
        for degree in range(91):
            theta = math.radians(degree)
            sine, cosine = math.sin(theta), math.cos(theta)
            center_x, center_z = radius*(1-cosine), radius*(sine-1)
            corners = [(center_x+x*cosine+z*sine, center_z-x*sine+z*cosine) for x, z in body]
            # 外侧L由两条半平面约束。内侧还需检查车身边跨过内角的情形。
            if any(x <= -25 or z >= 25 or (x >= 25 and z <= -25) for x, z in corners):
                fits = False
                break
            inner_dx, inner_dz = 25-center_x, -25-center_z
            inner_x, inner_z = inner_dx*cosine-inner_dz*sine, inner_dx*sine+inner_dz*cosine
            if abs(inner_x) <= half_width and -rear <= inner_z <= front:
                fits = False
                break
            for (x, z), (next_x, next_z) in zip(corners, corners[1:] + corners[:1]):
                if (x < 25 < next_x or next_x < 25 < x) and z+(25-x)*(next_z-z)/(next_x-x) <= -25:
                    fits = False
                    break
            if not fits:
                break
        if fits:
            return radius
    return None


def joint_racing_route(parameters):
    """连接任意正角度右弯的同偏置入口／出口。参数和输出距离均为地面投影代理量。

    以模型车道宽50计算余量：外侧由共同偏置约束，最靠近内角处在圆弧中点。
    根据该处到内侧折点的距离限制半径；偏置用于联络道接续钝角。
    返回车头投影最近点、弧后的有符号纵向进度和前视路线，供控速、续行和退出使用。
    """
    cx, cz, yaw, angle = parameters
    half = angle / 2
    secant = 1 / math.cos(half)
    radius_limit = ((25 + JOINT_OUTSET) * secant - JOINT_CLEARANCE) / (secant - 1)
    radius = min(30.0 if angle > 1 else 58.0, radius_limit)
    u, n = (math.sin(yaw), math.cos(yaw)), (math.cos(yaw), -math.sin(yaw))
    va, vz = math.sin(angle), math.cos(angle)
    tangent = -(radius - JOINT_OUTSET) * math.tan(half)
    center_x = radius - JOINT_OUTSET
    end_x = center_x - radius * vz
    end_z = tangent + radius * va
    arc_length = radius * angle
    qx, qz = -cx*n[0]-cz*n[1], -cx*u[0]-cz*u[1]
    arc_theta = max(0.0, min(angle, math.atan2(qz - tangent, center_x - qx)))
    exit_s = (qx - end_x) * va + (qz - end_z) * vz

    def point(s):
        if s <= 0:
            return -JOINT_OUTSET, tangent + s
        if s < arc_length:
            theta = s / radius
            return center_x - radius*math.cos(theta), tangent + radius*math.sin(theta)
        return end_x + (s - arc_length)*va, end_z + (s - arc_length)*vz

    def distance2(s):
        x, z = point(s)
        return (x - qx)**2 + (z - qz)**2

    along = min((min(0.0, qz - tangent), radius * arc_theta,
                 arc_length + max(0.0, exit_s)), key=distance2)
    route = []
    for ahead in (8, 16, 24, 32, 40, 48, 56):
        x, z = point(along + ahead)
        route.append((cx+x*n[0]+z*u[0], cz+x*n[1]+z*u[1]))
    x, z = route[2]
    ratio = RACING_TRACK*x/max(25.0, x*x+z*z)
    return dict(route=route, steering=round(max(-0.65, min(0.65, ratio))*1000), radius=radius,
                outset=JOINT_OUTSET, phase='entry' if along < 0 else ('arc' if along < arc_length else 'exit'),
                projection_s=along, entry_distance=max(0.0, -along), exit_s=exit_s)


def _racing_point(distance, radius, outset):
    """按连续弧长返回局部路线点(x,z)，坐标及弧长均为投影代理单位。

    distance=0是入弯直线与圆弧的切点；负值在入口直道，正值先走圆弧，
    超过四分之一圆周后进入出口直道。三个区间位置／切向连续，不按离散
    点号跳转，也不把相机看到角点等同于车辆已经到达入弯点。
    """
    tangent = outset-radius
    arc_length = radius*math.pi/2
    if distance < 0:
        return -outset, tangent+distance
    if distance <= arc_length:
        angle = distance/radius
        return radius-outset-radius*math.cos(angle), tangent+radius*math.sin(angle)
    return radius-outset+distance-arc_length, outset


def racing_route(parameters, include_nominal=True, *, radius=RACING_RADIUS,
                 offset=RACING_OUTSET, axle_offset=0.0):
    """返回当前模型的推荐线、差速请求及圆弧曲率，右正。

    parameters=(cx,cz,yaw,angle)来自当前观测模板；先外侧准备，再用圆弧
    连接两条路段。先把车头原点投影到入口直线／圆弧／出口直线，取真正
    最近点的连续弧长，再前视24代理单位。避免旧离散最近点带来的4单位
    跳动，更不使用角点纵距55..15强制施加30%..65%右转。
    返回路线、差速千分比、最近点阶段及距离；差速比≈轮距*x/(x²+z²)。
    左右符号由当前路线决定；只有调用方已确认的当前路径才能授予许可。
    不使用KEY后的累计时间，未知角度返回None，几何仍未标定为实际厘米。
    """
    cx,cz,yaw,angle = parameters
    if abs(angle-math.pi/2) > 0.01:
        return None
    u=(math.sin(yaw),math.cos(yaw)); n=(u[1],-u[0])
    # 车辆原点在入弯道路局部坐标中的位置。比较三段的最近候选，不能仅
    # 根据角点在相机坐标中的cz判断何时转弯；车头已经偏转时cz尤其不足。
    qx = -cx*n[0]-(cz+axle_offset)*n[1]
    qz = -cx*u[0]-(cz+axle_offset)*u[1]
    tangent=offset-radius
    arc_length=radius*math.pi/2
    angle_on_arc=max(0.0,min(math.pi/2,math.atan2(qz-tangent,radius-offset-qx)))
    choices=((min(0.0,qz-tangent),(-offset,min(qz,tangent))),
             (radius*angle_on_arc,(radius-offset-radius*math.cos(angle_on_arc),
                                   tangent+radius*math.sin(angle_on_arc))),
             (arc_length+max(0.0,qx-(radius-offset)),(max(qx,radius-offset),offset)))
    nearest_distance, _ = min(choices,key=lambda item:(item[1][0]-qx)**2+(item[1][1]-qz)**2)
    phase='entry' if nearest_distance<0 else ('arc' if nearest_distance<arc_length else 'exit')
    route=[]
    for ahead in (8,16,24,32,40,48,56):
        x,z=_racing_point(nearest_distance+ahead,radius,offset)
        route.append((cx+x*n[0]+z*u[0],cz+x*n[1]+z*u[1]))
    # 完整名义线只用于离线图示／包络检查，车载逐帧计算直接使用上方7点。
    points=[]
    if include_nominal:
        local=[]
        for along in range(-140,int(tangent),4):
            local.append((-offset,float(along)))
        for degree in range(0,91,5):
            a=math.radians(degree)
            local.append((radius-offset-radius*math.cos(a),offset-radius+radius*math.sin(a)))
        for along in range(int(radius-offset)+4,146,4):
            local.append((float(along),offset))
        points=[(cx+x*n[0]+z*u[0],cz+x*n[1]+z*u[1]) for x,z in local]
    x,z=route[2]
    z += axle_offset  # 差速以驱动轮轴为原点；上方route仍留在车头投影坐标作像素复核。
    ratio=RACING_TRACK*x/max(25.0,x*x+z*z)
    ratio=max(-0.65,min(0.65,ratio))
    return dict(route=route,nominal_path=points,steering=int(round(ratio*1000)),radius=radius,
                outset=offset,lookahead=24,geometry_calibrated=False,phase=phase,
                projection_s=nearest_distance,entry_distance=max(0.0,-nearest_distance),
                exit_s=qx-(radius-offset))
