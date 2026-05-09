#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
阿里云OSS工具类 - 基于 alibabacloud-oss-v2 SDK v2
官方文档: https://help.aliyun.com/zh/oss/developer-reference/2-0-manual-preview-version/

Flask 配置示例:
    app.config['OSS_CONFIG'] = {
        'enabled': True,
        'accessKeyId': 'your_access_key_id',
        'accessKeySecret': 'your_access_key_secret',
        'bucket': 'your_bucket_name',
        'region': 'cn-hangzhou',  # 地域ID
        'prefix': 'uploads',       # 文件前缀路径
    }
"""

import os
import io
import re
import hashlib
import subprocess
import tempfile
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, Union, Tuple, List
from flask import current_app, Flask

try:
    import alibabacloud_oss_v2 as oss
    OSS_AVAILABLE = True
except ImportError:
    OSS_AVAILABLE = False
    oss = None

UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'uploads')

class OSSUploader:
    """阿里云OSS上传器"""
    
    def __init__(self):
        self.enabled = False
        self.client = None
        self.bucket_name = None
        self.prefix = ''
        self.region = None
        self.endpoint = None
        self.custom_domain = None
    
    def init_app(self, app: Flask):
        """
        初始化OSS配置
        
        Args:
            app: Flask应用实例
        """
        config = app.config.get('OSS_CONFIG', {})
        self.enabled = config.get('enabled', False)
        
        if not self.enabled:
            app.logger.info('OSS未启用')
            return
        
        if not OSS_AVAILABLE:
            app.logger.warning('alibabacloud-oss-v2 未安装，OSS功能不可用')
            self.enabled = False
            return
        
        self.access_key_id = config['accessKeyId']
        self.access_key_secret = config['accessKeySecret']
        self.bucket_name = config['bucket']
        self.prefix = config.get('prefix', '')
        self.region = config.get('region', 'cn-hangzhou')
        self.endpoint = config.get('endpoint')  # 可选
        self.custom_domain = config.get('custom_domain')  # 可选
        
        # 创建凭证提供者
        credentials_provider = oss.credentials.StaticCredentialsProvider(
            access_key_id=self.access_key_id,
            access_key_secret=self.access_key_secret
        )
        
        # 加载配置
        cfg = oss.config.load_default()
        cfg.credentials_provider = credentials_provider
        cfg.region = self.region
        
        if self.endpoint:
            cfg.endpoint = self.endpoint
        
        # 创建客户端
        self.client = oss.Client(cfg)
        
        app.logger.info(f'OSS初始化成功: bucket={self.bucket_name}, prefix={self.prefix}, region={self.region}')
    
    def _get_oss_key(self, custom_name: str = None, ext: str = None) -> str:
        """
        生成OSS key
        
        Args:
            custom_name: 自定义文件名
            ext: 文件扩展名
            
        Returns:
            OSS key
        """
        date = datetime.now().strftime('%Y%m/%d')
        if custom_name:
            return f"{self.prefix}/{date}/{custom_name}"

        timestamp = datetime.now().strftime('%H%M%S')
        file_hash = hashlib.md5(str(datetime.now().timestamp()).encode()).hexdigest()[:8]

        oss_key = f"{self.prefix}/{date}/{timestamp}_{file_hash}"
        
        if ext:
            oss_key += ext
        
        return oss_key
    
    def _get_url(self, oss_key: str) -> str:
        """
        生成访问URL
        
        Args:
            oss_key: OSS key
            
        Returns:
            访问URL
        """
        # Generate URL
        if self.custom_domain:
            return f"{self.custom_domain}/{oss_key}"
        if self.endpoint:
            return f"{self.endpoint}/{oss_key}"
        return f"https://{self.bucket_name}.oss-{self.region}.aliyuncs.com/{oss_key}"
    
    def upload_file(self, file_obj, custom_name: str = None) -> Dict[str, Any]:
        """
        上传本地文件到OSS
        
        Args:
            file_obj: 文件对象
            custom_name: 自定义文件名
            
        Returns:
            dict: {
                'success': bool,
                'url': str,  # OSS URL
                'key': str,  # OSS key
                'error': str
            }
        """
        if not self.enabled:
            return {'success': False, 'error': 'OSS未启用'}
        
        try:

            filename = getattr(file_obj, 'filename', 'file')
            _, ext = os.path.splitext(filename)
            ext = ext.lower()
            oss_key = self._get_oss_key(custom_name, ext)

            # Handle both file path and file-like objects
            if hasattr(file_obj, 'read'):
                content = file_obj.read()
                content_type = getattr(file_obj, 'content_type', 'application/octet-stream')
            else:
                with open(file_obj, 'rb') as f:
                    content = f.read()
                content_type = 'application/octet-stream'

            result = self.client.put_object(
                oss.PutObjectRequest(
                    bucket=self.bucket_name,
                    key=oss_key,
                    body=content,
                    header={
                        'Content-Type': content_type
                    }
                )
            )            

            if result.status_code == 200:
                return {
                    'success': True,
                    'url': self._get_url(oss_key),
                    'key': oss_key,
                    'message': 'File uploaded successfully'
                }

            else:
                return {
                    'success': False,
                    'message': f'Upload failed with status code {result.status_code}',
                    'error': result.body.decode('utf-8') if hasattr(result, 'body') else str(e)
                }
                
        except Exception as e:
            return {'success': False, 'error': f'上传失败: HTTP {e}'}
        

    def upload_data(
        self,
        data: Union[bytes, io.BytesIO, str],
        filename: str,
        content_type: str = 'application/octet-stream'
    ) -> Dict[str, Any]:
        """
        上传二进制数据到OSS
        
        Args:
            data: 二进制数据或字符串
            filename: 文件名（用于生成key和扩展名）
            content_type: 内容类型
            
        Returns:
            dict: 同 upload_file
        """
        if not self.enabled:
            return {'success': False, 'error': 'OSS未启用'}
        
        try:
            # 生成OSS key
            ext = os.path.splitext(filename)[1]
            oss_key = self._get_oss_key(None, ext)
            
            # 转换数据
            if isinstance(data, str):
                body = data.encode('utf-8')
            elif isinstance(data, io.BytesIO):
                body = data.read()
            else:
                body = data
            
            # 上传数据
            result = self.client.put_object(
                oss.PutObjectRequest(
                    bucket=self.bucket_name,
                    key=oss_key,
                    body=body,
                    content_type=content_type
                )
            )
            
            if result.status_code == 200:
                return {
                    'success': True,
                    'url': self._get_url(oss_key),
                    'key': oss_key
                }
            else:
                return {'success': False, 'error': f'上传失败: HTTP {result.status_code}'}
                
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    def upload_stream(
        self,
        stream,
        custom_name: str = None,
        content_type: str = 'application/octet-stream'
    ) -> Dict[str, Any]:
        """
        上传流到OSS
        
        Args:
            stream: 文件流对象
            custom_name: 自定义文件名
            content_type: 内容类型
            
        Returns:
            dict: 同 upload_file
        """
        if not self.enabled:
            return {'success': False, 'error': 'OSS未启用'}
        
        try:
            # 生成OSS key
            ext = os.path.splitext(custom_name)[1] if custom_name else ''
            oss_key = self._get_oss_key(custom_name, ext)
            
            # 上传流
            result = self.client.put_object(
                oss.PutObjectRequest(
                    bucket=self.bucket_name,
                    key=oss_key,
                    body=stream,
                    content_type=content_type
                )
            )
            
            if result.status_code == 200:
                return {
                    'success': True,
                    'url': self._get_url(oss_key),
                    'key': oss_key
                }
            else:
                return {'success': False, 'error': f'上传失败: HTTP {result.status_code}'}
                
        except Exception as e:
            return {'success': False, 'error': str(e)}
    

    def delete_file(self, oss_key: str) -> bool:
        """
        删除OSS文件
        
        Args:
            oss_key: OSS key
            
        Returns:
            是否成功
        """
        if not self.enabled:
            return False
        
        try:
            result = self.client.delete_object(
                oss.DeleteObjectRequest(
                    bucket=self.bucket_name,
                    key=oss_key
                )
            )
            return result.status_code == 200 or result.status_code == 204
        except Exception as e:
            if hasattr(current_app, 'logger'):
                current_app.logger.error(f'删除OSS文件失败: {e}')
            return False
    
    def file_exists(self, oss_key: str) -> bool:
        """
        检查文件是否存在
        
        Args:
            oss_key: OSS key
            
        Returns:
            是否存在
        """
        if not self.enabled:
            return False
        
        try:
            result = self.client.head_object(
                oss.HeadObjectRequest(
                    bucket=self.bucket_name,
                    key=oss_key
                )
            )
            return result.status_code == 200
        except Exception:
            return False
    
    def get_url(self, oss_key: str) -> str:
        """
        获取文件访问URL
        
        Args:
            oss_key: OSS key
            
        Returns:
            访问URL
        """
        if not self.enabled:
            return ''
        return self._get_url(oss_key)
    
    def get_object(self, oss_key: str) -> Optional[bytes]:
        """
        获取文件内容
        
        Args:
            oss_key: OSS key
            
        Returns:
            文件内容（字节）或 None
        """
        if not self.enabled:
            return None
        
        try:
            result = self.client.get_object(
                oss.GetObjectRequest(
                    bucket=self.bucket_name,
                    key=oss_key
                )
            )
            if result.status_code == 200:
                return result.read()
            return None
        except Exception:
            return None
    
    def download_file(self, oss_key: str, file_path: str) -> bool:
        """
        下载文件到本地
        
        Args:
            oss_key: OSS key
            file_path: 本地保存路径
            
        Returns:
            是否成功
        """
        if not self.enabled:
            return False
        
        try:
            result = self.client.get_object_to_file(
                oss.GetObjectRequest(
                    bucket=self.bucket_name,
                    key=oss_key
                ),
                file_path
            )
            return result.status_code == 200
        except Exception as e:
            if hasattr(current_app, 'logger'):
                current_app.logger.error(f'下载OSS文件失败: {e}')
            return False
    
    def list_objects(
        self,
        prefix: str = '',
        max_keys: int = 100,
        continuation_token: str = None
    ) -> Dict[str, Any]:
        """
        列出OSS对象
        
        Args:
            prefix: 对象前缀过滤
            max_keys: 返回的最大对象数量
            continuation_token: 分页令牌
            
        Returns:
            包含对象列表的字典
        """
        if not self.enabled:
            return {'success': False, 'error': 'OSS未启用', 'objects': []}
        
        try:
            result = self.client.list_objects_v2(
                oss.ListObjectsV2Request(
                    bucket=self.bucket_name,
                    prefix=prefix,
                    max_keys=max_keys,
                    continuation_token=continuation_token
                )
            )
            
            objects = []
            if hasattr(result, 'contents') and result.contents:
                for obj in result.contents:
                    objects.append({
                        'key': obj.key,
                        'size': obj.size,
                        'last_modified': obj.last_modified,
                        'etag': obj.etag
                    })
            
            return {
                'success': True,
                'objects': objects,
                'is_truncated': getattr(result, 'is_truncated', False),
                'next_continuation_token': getattr(result, 'next_continuation_token', None)
            }
            
        except Exception as e:
            if hasattr(current_app, 'logger'):
                current_app.logger.error(f'列出OSS对象失败: {e}')
            return {'success': False, 'error': str(e), 'objects': []}
    
    def _get_content_type(self, file_path: str) -> str:
        """获取文件MIME类型"""
        import mimetypes
        content_type = mimetypes.guess_type(file_path)[0]
        return content_type or 'application/octet-stream'
    
    def extract_video_thumbnail(self, video_path: str, timestamp: str = '00:00:01') -> Optional[str]:
        """
        从视频提取封面缩略图
        
        Args:
            video_path: 视频文件路径
            timestamp: 截取时间点，默认第1秒（避免黑屏）
            
        Returns:
            缩略图临时文件路径，失败返回None
        """
        if not os.path.exists(video_path):
            return None
        
        try:
            # 创建临时文件
            fd, temp_path = tempfile.mkstemp(suffix='.jpg')
            os.close(fd)
            
            # 使用ffmpeg提取第一帧
            cmd = [
                'ffmpeg', '-y',  # 覆盖已存在的文件
                '-ss', timestamp,  # 跳到指定时间
                '-i', video_path,  # 输入文件
                '-vframes', '1',  # 只提取一帧
                '-q:v', '2',  # 输出质量 (2=高质量)
                '-f', 'image2',  # 输出格式
                temp_path
            ]

            print(f"ffmpeg command: {' '.join(cmd)}")
            
            result = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=30
            )
            
            if result.returncode == 0 and os.path.exists(temp_path):
                return temp_path
            else:
                # 尝试截取第0秒
                cmd[3] = '00:00:00'
                result = subprocess.run(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    timeout=30
                )
                if result.returncode == 0 and os.path.exists(temp_path):
                    return temp_path
                return None
                
        except Exception as e:
            if hasattr(current_app, 'logger'):
                current_app.logger.warning(f'提取视频封面失败: {e}')
            return None

    def get_user_folder(self, user_id, media_type='video'):
        """获取用户上传目录"""
        user_folder = os.path.join(UPLOAD_FOLDER, str(user_id), media_type)
        os.makedirs(user_folder, exist_ok=True)
        return user_folder
    
    def get_media_info(self, file_path: str, mime_type: str) -> dict:
        """
        获取媒体文件信息（duration、width、height）
        
        Args:
            file_path: 文件路径
            mime_type: 媒体类型
            
        Returns:
            dict: 包含媒体信息的字典
        """
        info = {'duration': None, 'width': None, 'height': None}
        
        try:
            if mime_type == 'image':
                from PIL import Image
                with Image.open(file_path) as img:
                    return {'width': img.width, 'height': img.height}
            
            # 视频/音频使用ffprobe
            import subprocess, json
            cmd = ['ffprobe', '-v', 'quiet', '-print_format', 'json', '-show_format', '-show_streams', file_path]
            result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10)
            
            if result.returncode == 0:
                data = json.loads(result.stdout.decode('utf-8'))
                streams = data.get('streams', [])
                
                video_stream = next((s for s in streams if s.get('codec_type') == 'video'), None)
                audio_stream = next((s for s in streams if s.get('codec_type') == 'audio'), None)
                
                # 视频尺寸
                if video_stream:
                    info['width'] = int(video_stream.get('width', 0))
                    info['height'] = int(video_stream.get('height', 0))
                
                # 时长
                duration = (data.get('format', {}).get('duration') or 
                          (video_stream and video_stream.get('duration')) or 
                          (audio_stream and audio_stream.get('duration')))
                
                if duration:
                    info['duration'] = int(float(duration))
                    
        except Exception as e:
            if hasattr(current_app, 'logger'):
                current_app.logger.warning(f'获取媒体信息失败: {e}')
        
        return info

    
    def upload_with_thumbnail(
        self,
        file_obj,
        userId,
        mime_type
    ) -> Dict[str, Any]:


        filename = getattr(file_obj, 'filename', 'file')
        ext = os.path.splitext(filename)[1]

        user_folder = self.get_user_folder(userId, mime_type)
        file_path = os.path.join(user_folder, filename)

        with open(file_path, 'wb') as f:
            f.write(file_obj.read())

        # 获取媒体文件信息
        media_info = self.get_media_info(file_path, mime_type)
        
        oss_key = self._get_oss_key(None, ext)

        print(f'oss_key: {oss_key}')
        print(f'media_info: {media_info}')

        result = self.client.put_object_from_file(
            oss.PutObjectRequest(
                bucket=self.bucket_name,
                key=oss_key
            ),
            file_path
        )
        
        if result.status_code == 200:
            result = {
                'success': True,
                'url': self._get_url(oss_key),
                'key': oss_key,
                'message': 'File uploaded successfully',
                **media_info  # 添加媒体信息
            }

            if mime_type == 'video':
                temp_cover = self.extract_video_thumbnail(file_path)
                # 上传封面
                if temp_cover and os.path.exists(temp_cover):
                    file_obj = open(temp_cover, 'rb')
                    name = os.path.basename(os.path.splitext(oss_key)[0])
                    cover_ext = os.path.splitext(temp_cover)[1]
                    cover_result = self.upload_file(file_obj, name + '_cover' + cover_ext)
                    if cover_result.get('success'):
                        result['cover_url'] = cover_result.get('url')
                    file_obj.close()
            elif mime_type == 'image':
                result['cover_url'] = result.get('url')

            return result
        else:
            return {
                'success': False,
                'message': f'Upload failed with status code {result.status_code}',
                'error': result.body.decode('utf-8') if hasattr(result, 'body') else str(e)
            }

# 全局单例
oss_uploader = OSSUploader()
