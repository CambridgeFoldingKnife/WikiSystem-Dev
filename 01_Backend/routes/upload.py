"""
文件上传路由
"""

from flask import request, jsonify
from routes import upload_bp
from services.file_service import FileService


@upload_bp.route("/api/upload", methods=["POST"])
def upload_file():
    """
    文件上传与解析接口
    支持 .md, .txt, .pdf, .docx 格式
    """
    try:
        # 检查是否有文件
        if "file" not in request.files:
            return jsonify({"code": 1, "msg": "未找到上传文件", "data": None}), 400

        file = request.files["file"]
        if file.filename == "":
            return jsonify({"code": 1, "msg": "未选择文件", "data": None}), 400

        # 验证文件扩展名
        is_valid, error_msg = FileService.validate_file_extension(file.filename)
        if not is_valid:
            return jsonify({"code": 1, "msg": error_msg, "data": None}), 400

        # 保存文件
        file_path = FileService.save_uploaded_file(file, file.filename)

        # 提取文本
        text_content = FileService.extract_text(file_path)

        # 分析文本
        analysis = FileService.get_text_analysis(text_content)

        return jsonify({
            "code": 0,
            "msg": f"文件上传并解析成功{' - ' + analysis['warning'] if analysis['warning'] else ''}",
            "data": {
                "filename": file_path.name,
                "text_length": analysis["text_length"],
                "estimated_tokens": analysis["estimated_tokens"],
                "text_preview": analysis["text_preview"],
                "text_content": text_content,
                "warning": analysis["warning"]
            }
        })

    except Exception as e:
        return jsonify({"code": 1, "msg": f"上传处理失败: {str(e)}", "data": None}), 500
