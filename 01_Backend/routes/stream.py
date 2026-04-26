"""
SSE (Server-Sent Events) 路由
提供实时进度推送服务
"""

import json
import time
import traceback
from flask import Response, stream_with_context
from routes import stream_bp
from services.async_content_service import async_content_service, TaskStatus


@stream_bp.route("/api/stream/<task_id>")
def stream_task_progress(task_id):
    """
    SSE流式推送任务进度
    
    返回事件流：
    - progress: 进度更新 {progress, status, current_step}
    - chunk: 内容块 {chunk, content_so_far}
    - complete: 完成 {content, result}
    - error: 错误 {error}
    """
    
    def generate():
        task = async_content_service.get_task(task_id)
        if not task:
            yield f"event: error\ndata: {json.dumps({'error': '任务不存在'})}\n\n"
            return
        
        # 发送初始状态
        yield f"event: init\ndata: {json.dumps({
            'task_id': task_id,
            'status': task.status.value,
            'progress': task.progress,
            'current_step': task.current_step
        })}\n\n"
        
        last_progress = -1
        last_content_len = 0
        sent_complete = False
        max_iterations = 3000  # 30秒超时保护
        
        # 轮询任务状态
        for iteration in range(max_iterations):
            try:
                task = async_content_service.get_task(task_id)
                if not task:
                    yield f"event: error\ndata: {json.dumps({'error': '任务丢失'})}\n\n"
                    break
                
                # 进度更新
                if task.progress != last_progress:
                    last_progress = task.progress
                    yield f"event: progress\ndata: {json.dumps({
                        'progress': task.progress,
                        'status': task.status.value,
                        'current_step': task.current_step
                    })}\n\n"
                
                # 内容更新（流式生成时）
                if task.status == TaskStatus.STREAMING and len(task.content) > last_content_len:
                    new_content = task.content[last_content_len:]
                    last_content_len = len(task.content)
                    yield f"event: chunk\ndata: {json.dumps({
                        'chunk': new_content,
                        'content_so_far': task.content
                    })}\n\n"
                
                # 完成或失败
                if task.status == TaskStatus.COMPLETED and not sent_complete:
                    sent_complete = True
                    complete_data = {
                        'content': task.content,
                        'result': task.result,
                        'progress': 100
                    }
                    # 添加知识缺口信息（如果有）
                    if hasattr(task, 'knowledge_gap') and task.knowledge_gap:
                        complete_data['knowledge_gap'] = task.knowledge_gap
                    
                    yield f"event: complete\ndata: {json.dumps(complete_data)}\n\n"
                    break
                
                if task.status == TaskStatus.FAILED:
                    yield f"event: error\ndata: {json.dumps({
                        'error': task.error,
                        'progress': task.progress
                    })}\n\n"
                    break
                
                if task.status == TaskStatus.CANCELLED:
                    yield f"event: cancelled\ndata: {json.dumps({'message': '任务已取消'})}\n\n"
                    break
                
                time.sleep(0.1)  # 100ms轮询一次，更快响应状态变化
            except Exception as e:
                print(f"[SSE] 轮询异常: {e}")
                traceback.print_exc()
                # 继续轮询，不中断
        
        # 超时保护：如果循环结束还没发送complete，强制发送
        if not sent_complete:
            task = async_content_service.get_task(task_id)
            if task and task.status == TaskStatus.COMPLETED:
                sent_complete = True
                complete_data = {
                    'content': task.content,
                    'result': task.result,
                    'progress': 100
                }
                if hasattr(task, 'knowledge_gap') and task.knowledge_gap:
                    complete_data['knowledge_gap'] = task.knowledge_gap
                yield f"event: complete\ndata: {json.dumps(complete_data)}\n\n"
            elif task:
                yield f"event: error\ndata: {json.dumps({
                    'error': f'任务超时 (状态: {task.status.value})',
                    'progress': task.progress
                })}\n\n"
            else:
                yield f"event: error\ndata: {json.dumps({'error': '任务不存在'})}\n\n"
    
    return Response(
        stream_with_context(generate()),
        mimetype='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'X-Accel-Buffering': 'no'  # 禁用Nginx缓冲
        }
    )


@stream_bp.route("/api/stream")
def stream_example():
    """SSE示例端点"""
    def generate():
        for i in range(10):
            yield f"data: {json.dumps({'progress': i * 10, 'message': f'步骤 {i+1}'})}\n\n"
            time.sleep(1)
        yield f"data: {json.dumps({'progress': 100, 'message': '完成'})}\n\n"
    
    return Response(
        stream_with_context(generate()),
        mimetype='text/event-stream'
    )
