#!/usr/bin/env python3
"""
检查现有模型的特征数量
"""

import lightgbm as lgb
import json

print("🔍 检查现有模型特征数量...")

models = [
    ('基础模型', 'btc_price_prediction_model.txt'),
    ('增强模型', 'btc_price_prediction_model_enhanced.txt')
]

for name, model_file in models:
    try:
        model = lgb.Booster(model_file=model_file)
        feature_count = model.num_feature()
        print(f"✅ {name} ({model_file}): {feature_count}个特征")
        
        # 检查对应的info文件
        info_file = model_file.replace('.txt', '_info.json').replace('btc_price_prediction_model', 'model_info')
        try:
            with open(info_file, 'r') as f:
                info = json.load(f)
                print(f"   配置特征数: {info.get('feature_count', 'unknown')}")
                print(f"   训练精度: {info.get('performance', {}).get('accuracy', 'unknown')}")
                
                if 'features' in info:
                    print(f"   特征列表: {', '.join(info['features'][:5])}...")
        except:
            print(f"   无配置信息")
            
    except Exception as e:
        print(f"❌ {name}: 加载失败 - {e}")
    print()

# 检查配置文件中的特征数量
try:
    with open('enhanced_ml_config.json', 'r') as f:
        config = json.load(f)
    
    print("📊 配置文件中的特征集:")
    for config_name, config_data in config['feature_configs'].items():
        feature_count = len(config_data['features'])
        print(f"   {config_name}: {feature_count}个特征 - {config_data['description']}")
        
except Exception as e:
    print(f"❌ 配置文件读取失败: {e}")

print("\n🎯 结论:")
print("- 需要训练30因子和51因子的新模型")
print("- 现有增强模型只有22个特征")