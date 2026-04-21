# ==================== 第一部分：模拟数据生成 ====================
import numpy as np
import pandas as pd
from geopy.distance import geodesic

# 1. 设定一个模拟城市范围（经纬度边界，例如北京市区范围）
# 经度范围：116.2 ~ 116.6，纬度范围：39.8 ~ 40.1
LNG_MIN, LNG_MAX = 116.2, 116.6
LAT_MIN, LAT_MAX = 39.8, 40.1

# 2. 司机当前位置（随机生成一个点）
driver_current = (np.random.uniform(LAT_MIN, LAT_MAX),
                  np.random.uniform(LNG_MIN, LNG_MAX))

# 3. 司机家庭地址（随机生成另一个点，通常在市区内）
home_address = (np.random.uniform(LAT_MIN, LAT_MAX),
                np.random.uniform(LNG_MIN, LNG_MAX))

print(f"司机当前位置: {driver_current}")
print(f"司机家庭地址: {home_address}\n")

# 4. 生成订单数量
NUM_ORDERS = 100

orders = []
for order_id in range(1, NUM_ORDERS + 1):
    # 每个订单包含起点和终点，都是随机生成的坐标
    start = (np.random.uniform(LAT_MIN, LAT_MAX),
             np.random.uniform(LNG_MIN, LNG_MAX))
    end = (np.random.uniform(LAT_MIN, LAT_MAX),
           np.random.uniform(LNG_MIN, LNG_MAX))
    # 模拟订单预估收入（单位：元，随机20~80元）
    income = np.random.uniform(20, 80)
    orders.append({
        'order_id': order_id,
        'start_lat': start[0],
        'start_lng': start[1],
        'end_lat': end[0],
        'end_lng': end[1],
        'income': income
    })

df_orders = pd.DataFrame(orders)
print("前5条订单预览：")
print(df_orders.head())
print(f"\n共生成 {len(df_orders)} 个订单。")


# ==================== 第二部分：顺路匹配算法 ====================

# 辅助函数：计算两个坐标点之间的距离（公里）
def distance(coord1, coord2):
    # coord1, coord2 均为 (lat, lng)
    return geodesic(coord1, coord2).kilometers


# 司机直接回家的距离
direct_home_distance = distance(driver_current, home_address)

# 存储每个订单的评分
recommendations = []

for idx, row in df_orders.iterrows():
    start = (row['start_lat'], row['start_lng'])
    end = (row['end_lat'], row['end_lng'])

    # 总路程：司机 -> 乘客起点 -> 乘客终点 -> 家
    total_distance = (distance(driver_current, start) +
                      distance(start, end) +
                      distance(end, home_address))

    # 绕路系数 = 总路程 / 直接回家距离
    detour_ratio = total_distance / direct_home_distance

    # 得分 = 收入 / (绕路系数 + 0.1)  收入越高、绕路越少，得分越高
    score = row['income'] / (detour_ratio + 0.1)

    recommendations.append({
        'order_id': row['order_id'],
        'income': row['income'],
        'detour_ratio': detour_ratio,
        'total_km': total_distance,
        'score': score,
        'start': start,
        'end': end
    })

# 按得分从高到低排序
recommendations_sorted = sorted(recommendations, key=lambda x: x['score'], reverse=True)

# 显示推荐的前5个订单
print("\n========== 推荐给司机的顺路订单（Top 5） ==========")
top_n = 5
for i in range(top_n):
    rec = recommendations_sorted[i]
    print(
        f"排名 {i + 1}: 订单号 {rec['order_id']} | 收入 {rec['income']:.2f}元 | 绕路系数 {rec['detour_ratio']:.2f} | 总路程 {rec['total_km']:.2f}km | 得分 {rec['score']:.2f}")
# ==================== 第三部分：地图可视化（展示Top1订单的路线） ====================
import folium

# 取排名第一的订单
best = recommendations_sorted[0]

# 创建地图，以司机当前位置为中心
map_center = driver_current
m = folium.Map(location=map_center, zoom_start=13)

# 添加标记
folium.Marker(driver_current, popup='司机当前位置', icon=folium.Icon(color='blue')).add_to(m)
folium.Marker(home_address, popup='家', icon=folium.Icon(color='green')).add_to(m)
folium.Marker(best['start'], popup=f"乘客起点 (订单{best['order_id']})", icon=folium.Icon(color='orange')).add_to(m)
folium.Marker(best['end'], popup='乘客终点', icon=folium.Icon(color='red')).add_to(m)

# 画路线：司机 -> 乘客起点 -> 乘客终点 -> 家
route_coords = [driver_current, best['start'], best['end'], home_address]
folium.PolyLine(route_coords, color='purple', weight=5, opacity=0.7).add_to(m)

# 保存地图为HTML文件，用浏览器打开查看
m.save('顺路路线图.html')
print("\n地图已生成，请在项目目录下打开 '顺路路线图.html' 查看。")