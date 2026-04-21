from flask import Flask, render_template, request, jsonify
import numpy as np
import pandas as pd
from geopy.distance import geodesic
import random

app = Flask(__name__)

# 城市边界（青岛黄岛区）
BOUNDARY = {
    'lng_min': 120.0, 'lng_max': 120.3,
    'lat_min': 35.8, 'lat_max': 36.0
}


def generate_mock_orders(home_address, num=100):
    """生成偏向家庭地址的模拟订单"""
    orders = []
    for i in range(num):
        start_lat = np.random.uniform(BOUNDARY['lat_min'], BOUNDARY['lat_max'])
        start_lng = np.random.uniform(BOUNDARY['lng_min'], BOUNDARY['lng_max'])
        # 70%概率终点在家庭附近
        if home_address and np.random.rand() < 0.7:
            end_lat = home_address[0] + np.random.uniform(-0.05, 0.05)
            end_lng = home_address[1] + np.random.uniform(-0.05, 0.05)
            end_lat = np.clip(end_lat, BOUNDARY['lat_min'], BOUNDARY['lat_max'])
            end_lng = np.clip(end_lng, BOUNDARY['lng_min'], BOUNDARY['lng_max'])
        else:
            end_lat = np.random.uniform(BOUNDARY['lat_min'], BOUNDARY['lat_max'])
            end_lng = np.random.uniform(BOUNDARY['lng_min'], BOUNDARY['lng_max'])
        income = np.random.uniform(20, 80)
        orders.append({
            'order_id': i + 1,
            'start_lat': start_lat,
            'start_lng': start_lng,
            'end_lat': end_lat,
            'end_lng': end_lng,
            'income': income
        })
    return pd.DataFrame(orders)


def compute_scores(orders_df, driver_current, home_address):
    direct_dist = geodesic(driver_current, home_address).km
    if direct_dist == 0:
        direct_dist = 0.001
    results = []
    for _, row in orders_df.iterrows():
        start = (row['start_lat'], row['start_lng'])
        end = (row['end_lat'], row['end_lng'])
        total_dist = (geodesic(driver_current, start).km +
                      geodesic(start, end).km +
                      geodesic(end, home_address).km)
        detour = total_dist / direct_dist
        score = row['income'] / (detour + 0.1)
        results.append({
            'order_id': int(row['order_id']),
            'income': row['income'],
            'detour_ratio': round(detour, 2),
            'total_km': round(total_dist, 2),
            'score': round(score, 2),
            'start': [start[0], start[1]],
            'end': [end[0], end[1]]
        })
    # 按得分降序
    results.sort(key=lambda x: x['score'], reverse=True)
    return results


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/recommend', methods=['POST'])
def recommend():
    data = request.get_json()
    driver_lat = float(data['driver_lat'])
    driver_lng = float(data['driver_lng'])
    home_lat = float(data['home_lat'])
    home_lng = float(data['home_lng'])
    driver_current = (driver_lat, driver_lng)
    home_address = (home_lat, home_lng)

    # 生成订单并计算推荐
    orders_df = generate_mock_orders(home_address, num=100)
    recommendations = compute_scores(orders_df, driver_current, home_address)
    top5 = recommendations[:5]

    # 计算对比实验
    all_results = []
    for r in recommendations:
        all_results.append({
            'detour_ratio': r['detour_ratio'],
            'income': r['income'],
            'score': r['score']
        })
    random_one = random.choice(all_results)
    max_income_one = max(all_results, key=lambda x: x['income'])
    our_one = max(all_results, key=lambda x: x['score'])

    comparison = {
        'random': {'detour': random_one['detour_ratio'], 'income': random_one['income'], 'score': random_one['score']},
        'max_income': {'detour': max_income_one['detour_ratio'], 'income': max_income_one['income'],
                       'score': max_income_one['score']},
        'our': {'detour': our_one['detour_ratio'], 'income': our_one['income'], 'score': our_one['score']}
    }

    # 获取最优订单的路线坐标（用于地图）
    best = recommendations[0]
    route_coords = [
        [driver_lat, driver_lng],
        best['start'],
        best['end'],
        [home_lat, home_lng]
    ]

    return jsonify({
        'top5': top5,
        'comparison': comparison,
        'route_coords': route_coords,
        'driver_current': [driver_lat, driver_lng],
        'home_address': [home_lat, home_lng]
    })


if __name__ == '__main__':
    app.run(debug=True)