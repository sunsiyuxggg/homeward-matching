# -*- coding: utf-8 -*-
"""
项目名称：顺路回家 - 网约车司机订单匹配系统
作者：孙思雨
功能：根据司机当前位置和家庭地址，推荐最顺路且收入合理的订单
"""


import numpy as np
import pandas as pd
from geopy.distance import geodesic
from geopy.geocoders import Nominatim
import time
import folium
import warnings
warnings.filterwarnings('ignore')

class HomewardMatcher:
    def __init__(self, city_boundary=None, num_orders=100):
        self.boundary = city_boundary or {
            'lng_min': 116.2, 'lng_max': 116.6,
            'lat_min': 39.8, 'lat_max': 40.1
        }
        self.num_orders = num_orders
        self.driver_current = None
        self.home_address = None
        self.orders_df = None
        self.recommendations = []

    @staticmethod
    def geocode_location(place_name):
        geolocator = Nominatim(user_agent="homeward_matcher")
        try:
            location = geolocator.geocode(place_name, timeout=5)
            if location:
                return (location.latitude, location.longitude)
            else:
                print(f"未找到地点: {place_name}")
                return None
        except Exception as e:
            print(f"地理编码失败: {e}")
            return None

    def input_locations_interactively(self):
        print("\n===== 设置司机信息 =====")
        while True:
            choice = input("请输入司机当前位置（地名 或 纬度,经度）：").strip()
            if ',' in choice:
                try:
                    parts = choice.split(',')
                    lat = float(parts[0].strip())
                    lng = float(parts[1].strip())
                    self.driver_current = (lat, lng)
                    print(f"当前位置设置为: ({lat}, {lng})")
                    break
                except:
                    print("经纬度格式错误")
            else:
                coord = self.geocode_location(choice)
                if coord:
                    self.driver_current = coord
                    print(f"当前位置: {choice} -> {coord}")
                    break
                else:
                    print("无法识别，请重新输入")
            time.sleep(1)

        while True:
            choice = input("请输入家庭地址（地名 或 纬度,经度）：").strip()
            if ',' in choice:
                try:
                    parts = choice.split(',')
                    lat = float(parts[0].strip())
                    lng = float(parts[1].strip())
                    self.home_address = (lat, lng)
                    print(f"家庭地址设置为: ({lat}, {lng})")
                    break
                except:
                    print("经纬度格式错误")
            else:
                coord = self.geocode_location(choice)
                if coord:
                    self.home_address = coord
                    print(f"家庭地址: {choice} -> {coord}")
                    break
                else:
                    print("无法识别，请重新输入")
            time.sleep(1)

    def generate_mock_orders(self, biased=True, home_bias_prob=0.7, home_radius=0.05):
        """
        生成模拟订单
        :param biased: 是否使订单终点偏向家庭地址
        :param home_bias_prob: 偏向概率（0~1）
        :param home_radius: 偏向时终点在家庭地址周围的半径（经纬度度数，约5公里）
        """
        orders = []
        for order_id in range(1, self.num_orders + 1):
            # 起点完全随机
            start = (np.random.uniform(self.boundary['lat_min'], self.boundary['lat_max']),
                     np.random.uniform(self.boundary['lng_min'], self.boundary['lng_max']))

            # 决定终点生成方式
            if biased and self.home_address is not None and np.random.rand() < home_bias_prob:
                # 在家庭地址附近随机偏移
                lat_offset = np.random.uniform(-home_radius, home_radius)
                lng_offset = np.random.uniform(-home_radius, home_radius)
                end_lat = self.home_address[0] + lat_offset
                end_lng = self.home_address[1] + lng_offset
                # 确保不超出城市边界
                end_lat = np.clip(end_lat, self.boundary['lat_min'], self.boundary['lat_max'])
                end_lng = np.clip(end_lng, self.boundary['lng_min'], self.boundary['lng_max'])
                end = (end_lat, end_lng)
            else:
                end = (np.random.uniform(self.boundary['lat_min'], self.boundary['lat_max']),
                       np.random.uniform(self.boundary['lng_min'], self.boundary['lng_max']))

            income = np.random.uniform(20, 80)
            orders.append({
                'order_id': order_id,
                'start_lat': start[0],
                'start_lng': start[1],
                'end_lat': end[0],
                'end_lng': end[1],
                'income': income
            })
        self.orders_df = pd.DataFrame(orders)
        print(f"已生成 {self.num_orders} 个模拟订单（边界：{self.boundary}，终点偏向家庭概率={home_bias_prob}）")

    def distance(self, coord1, coord2):
        return geodesic(coord1, coord2).kilometers

    def compute_scores(self):
        direct_home_dist = self.distance(self.driver_current, self.home_address)
        if direct_home_dist == 0:
            direct_home_dist = 0.001

        recommendations = []
        for _, row in self.orders_df.iterrows():
            start = (row['start_lat'], row['start_lng'])
            end = (row['end_lat'], row['end_lng'])
            total_dist = (self.distance(self.driver_current, start) +
                          self.distance(start, end) +
                          self.distance(end, self.home_address))
            detour_ratio = total_dist / direct_home_dist
            score = row['income'] / (detour_ratio + 0.1)
            recommendations.append({
                'order_id': int(row['order_id']),
                'income': row['income'],
                'detour_ratio': detour_ratio,
                'total_km': total_dist,
                'score': score,
                'start': start,
                'end': end
            })
        self.recommendations = sorted(recommendations, key=lambda x: x['score'], reverse=True)

    def show_top_n(self, n=5):
        print(f"\n===== 推荐给司机的顺路订单（Top {n}） =====")
        for i, rec in enumerate(self.recommendations[:n]):
            print(f"排名 {i+1}: 订单号 {rec['order_id']} | 收入 {rec['income']:.2f}元 "
                  f"| 绕路系数 {rec['detour_ratio']:.2f} | 总路程 {rec['total_km']:.2f}km "
                  f"| 得分 {rec['score']:.2f}")

    def visualize_top_one(self, filename='顺路路线图.html'):
        if not self.recommendations:
            print("没有推荐结果")
            return
        best = self.recommendations[0]
        m = folium.Map(location=self.driver_current, zoom_start=13)
        folium.Marker(self.driver_current, popup='司机当前位置', icon=folium.Icon(color='blue')).add_to(m)
        folium.Marker(self.home_address, popup='家', icon=folium.Icon(color='green')).add_to(m)
        folium.Marker(best['start'], popup=f"乘客起点 (订单{best['order_id']})", icon=folium.Icon(color='orange')).add_to(m)
        folium.Marker(best['end'], popup='乘客终点', icon=folium.Icon(color='red')).add_to(m)
        route_coords = [self.driver_current, best['start'], best['end'], self.home_address]
        folium.PolyLine(route_coords, color='purple', weight=5, opacity=0.7).add_to(m)
        m.save(filename)
        print(f"地图已生成: {filename}")

    def visualize_comparison(self):
        """
        生成三张地图，分别展示随机派单、只看收入派单、我们的算法派单的路线
        """
        if self.orders_df is None or self.driver_current is None:
            print("请先完成位置输入和订单生成")
            return

        direct_home_dist = self.distance(self.driver_current, self.home_address)
        if direct_home_dist == 0:
            direct_home_dist = 0.001

        # 重新计算所有订单的绕路系数和得分（避免依赖之前的状态）
        results = []
        for _, row in self.orders_df.iterrows():
            start = (row['start_lat'], row['start_lng'])
            end = (row['end_lat'], row['end_lng'])
            total_dist = (self.distance(self.driver_current, start) +
                          self.distance(start, end) +
                          self.distance(end, self.home_address))
            detour_ratio = total_dist / direct_home_dist
            score = row['income'] / (detour_ratio + 0.1)
            results.append({
                'order_id': int(row['order_id']),
                'income': row['income'],
                'detour_ratio': detour_ratio,
                'score': score,
                'start': start,
                'end': end
            })

        # 获取三个订单
        import random
        random_order = random.choice(results)
        max_income_order = max(results, key=lambda x: x['income'])
        our_order = max(results, key=lambda x: x['score'])

        # 通用画图函数
        def create_map(order, title, filename):
            m = folium.Map(location=self.driver_current, zoom_start=13)
            folium.Marker(self.driver_current, popup='司机当前位置', icon=folium.Icon(color='blue')).add_to(m)
            folium.Marker(self.home_address, popup='家', icon=folium.Icon(color='green')).add_to(m)
            folium.Marker(order['start'], popup=f"乘客起点 (订单{order['order_id']})",
                          icon=folium.Icon(color='orange')).add_to(m)
            folium.Marker(order['end'], popup='乘客终点', icon=folium.Icon(color='red')).add_to(m)
            route_coords = [self.driver_current, order['start'], order['end'], self.home_address]
            folium.PolyLine(route_coords, color='purple', weight=5, opacity=0.7).add_to(m)
            # 添加标题（用HTML）
            title_html = f'<h3 align="center">{title}</h3>'
            m.get_root().html.add_child(folium.Element(title_html))
            m.save(filename)
            print(f"对比地图已保存: {filename}")

        create_map(random_order, "随机派单路线", "对比_随机派单.html")
        create_map(max_income_order, "只看收入派单路线", "对比_只看收入.html")
        create_map(our_order, "我们的算法派单路线", "对比_我们的算法.html")
        print("三张对比地图已生成，请打开对应的HTML文件查看。")
    def compare_baselines(self):
        """
        对比三种策略：
        1. 随机派单（随机选一个订单）
        2. 只看收入派单（选收入最高的订单）
        3. 我们的算法（按得分排序，取第一个）
        """
        if self.orders_df is None or self.driver_current is None:
            print("请先完成位置输入和订单生成")
            return

        direct_home_dist = self.distance(self.driver_current, self.home_address)
        if direct_home_dist == 0:
            direct_home_dist = 0.001

        # 预先计算每个订单的绕路系数和得分（复用compute_scores中的逻辑）
        results = []
        for _, row in self.orders_df.iterrows():
            start = (row['start_lat'], row['start_lng'])
            end = (row['end_lat'], row['end_lng'])
            total_dist = (self.distance(self.driver_current, start) +
                          self.distance(start, end) +
                          self.distance(end, self.home_address))
            detour_ratio = total_dist / direct_home_dist
            score = row['income'] / (detour_ratio + 0.1)
            results.append({
                'order_id': int(row['order_id']),
                'income': row['income'],
                'detour_ratio': detour_ratio,
                'score': score
            })

        # 策略1：随机选一个订单
        import random
        random_order = random.choice(results)
        # 策略2：只看收入最高
        max_income_order = max(results, key=lambda x: x['income'])
        # 策略3：我们的算法（得分最高）
        our_order = max(results, key=lambda x: x['score'])

        # 计算平均指标（如果展示多个订单的平均值会更科学，但这里用单个订单对比也足够说明趋势）
        print("\n===== 对比实验（单次派单） =====")
        print(f"{'策略':<12} {'订单号':<6} {'收入(元)':<10} {'绕路系数':<10} {'得分':<10}")
        print("-" * 50)
        print(f"{'随机派单':<12} {random_order['order_id']:<6} {random_order['income']:<10.2f} {random_order['detour_ratio']:<10.2f} {random_order['score']:<10.2f}")
        print(f"{'只看收入派单':<12} {max_income_order['order_id']:<6} {max_income_order['income']:<10.2f} {max_income_order['detour_ratio']:<10.2f} {max_income_order['score']:<10.2f}")
        print(f"{'我们的算法':<12} {our_order['order_id']:<6} {our_order['income']:<10.2f} {our_order['detour_ratio']:<10.2f} {our_order['score']:<10.2f}")

        # 额外：计算全部订单的平均绕路系数和收入（作为参考）
        avg_detour = np.mean([r['detour_ratio'] for r in results])
        avg_income = np.mean([r['income'] for r in results])
        print(f"\n全体订单平均绕路系数: {avg_detour:.2f} | 平均收入: {avg_income:.2f}元")
        print("结论：我们的算法在绕路系数和收入之间取得平衡，得分最高。")

    def run_pipeline(self):
        self.input_locations_interactively()
        self.generate_mock_orders()
        self.compute_scores()
        self.show_top_n()
        self.visualize_top_one()
        self.compare_baselines()   # 自动运行对比实验
        self.visualize_comparison()


# ==================== 主程序入口 ====================
if __name__ == "__main__":
    # 使用真实城市边界：青岛黄岛区
    boundary = {
        'lng_min': 120.0,
        'lng_max': 120.3,
        'lat_min': 35.8,
        'lat_max': 36.0
    }
    matcher = HomewardMatcher(city_boundary=boundary, num_orders=100)
    matcher.run_pipeline()
