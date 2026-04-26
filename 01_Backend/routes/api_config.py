"""
API配置管理路由
允许前端动态设置API Key, Base URL和模型名称
"""

from flask import request, jsonify
from routes import api_config_bp
from config import Config


@api_config_bp.route("/api/config", methods=["GET"])
def get_api_config():
    """获取当前API配置（不返回完整的API Key，只返回掩码后的版本）"""
    config = Config.get_api_config()
    api_key = config.get("api_key", "")
    masked_key = api_key[:4] + "****" + api_key[-4:] if len(api_key) > 8 else "****"
    
    return jsonify({
        "code": 0,
        "msg": "success",
        "data": {
            "api_base_url": config.get("api_base_url", ""),
            "model_name": config.get("model_name", ""),
            "api_key_masked": masked_key,
            "has_api_key": bool(api_key)
        }
    })


@api_config_bp.route("/api/config", methods=["POST"])
def update_api_config():
    """更新API配置"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({"code": 1, "msg": "请求体不能为空", "data": None}), 400
        
        api_key = data.get("api_key", "")
        api_base_url = data.get("api_base_url", "")
        model_name = data.get("model_name", "")
        
        if not api_key or not api_base_url or not model_name:
            return jsonify({"code": 1, "msg": "API Key, Base URL 和模型名称均不能为空", "data": None}), 400
        
        config = Config.set_api_config(api_key, api_base_url, model_name)
        
        return jsonify({
            "code": 0,
            "msg": "配置保存成功",
            "data": {
                "api_base_url": config["api_base_url"],
                "model_name": config["model_name"],
                "api_key_masked": api_key[:4] + "****" + api_key[-4:] if len(api_key) > 8 else "****"
            }
        })
    except Exception as e:
        return jsonify({"code": 1, "msg": f"保存配置失败: {str(e)}", "data": None}), 500


@api_config_bp.route("/api/config/validate", methods=["POST"])
def validate_api_config():
    """验证API配置是否可用"""
    import requests
    try:
        data = request.get_json()
        if not data:
            return jsonify({"code": 1, "msg": "请求体不能为空", "data": None}), 400
        
        api_key = data.get("api_key", "")
        api_base_url = data.get("api_base_url", "")
        model_name = data.get("model_name", "")
        
        if not api_key or not api_base_url or not model_name:
            return jsonify({"code": 1, "msg": "请完整填写所有配置项", "data": None}), 400
        
        # 自动补全 /chat/completions 路径
        if not api_base_url.endswith('/chat/completions'):
            api_base_url = api_base_url.rstrip('/') + '/chat/completions'
        
        # 发送一个最小请求验证连接
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": model_name,
            "messages": [{"role": "user", "content": "Hi"}],
            "max_tokens": 1
        }
        
        print(f"[Config Validate] 验证API: url={api_base_url}, model={model_name}")
        response = requests.post(api_base_url, headers=headers, json=payload, timeout=15)
        response.raise_for_status()
        result = response.json()
        
        if "choices" in result:
            return jsonify({
                "code": 0,
                "msg": "API配置验证成功",
                "data": {"valid": True}
            })
        else:
            return jsonify({"code": 1, "msg": "API返回格式异常", "data": {"valid": False}}), 400
            
    except requests.exceptions.Timeout:
        return jsonify({"code": 1, "msg": "连接超时，请检查网络或Base URL", "data": {"valid": False}}), 408
    except requests.exceptions.HTTPError as e:
        status_code = e.response.status_code
        error_msg = f"HTTP {status_code}"
        try:
            error_detail = e.response.json().get("error", {}).get("message", "")
            if error_detail:
                error_msg += f": {error_detail}"
        except:
            pass
        return jsonify({"code": 1, "msg": error_msg, "data": {"valid": False}}), status_code
    except Exception as e:
        return jsonify({"code": 1, "msg": f"验证失败: {str(e)}", "data": {"valid": False}}), 500
