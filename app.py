#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
视频分发工具 - Flask主应用
"""
import os
from flask import Flask, send_from_directory, jsonify, abort
from flask_cors import CORS
from dotenv import load_dotenv
import logging


# 加载环境变量
load_dotenv()

# 初始化应用
app = Flask(__name__, static_folder='static')

# Flask 基础配置
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key-2024')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///video_distribute.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = os.environ.get('SQLALCHEMY_TRACK_MODIFICATIONS', 'False').lower() == 'true'
app.config['MAX_CONTENT_LENGTH'] = int(os.environ.get('MAX_CONTENT_LENGTH', '10737418240'))  # 10GB 最大上传

# OSS配置
app.config['OSS_CONFIG'] = {
  "enabled": os.environ.get('OSS_ENABLED', 'True').lower() == 'true',
  "region": os.environ.get('OSS_REGION', 'cn-qingdao'),
  "accessKeyId": os.environ.get('OSS_ACCESS_KEY_ID', ''),
  "accessKeySecret": os.environ.get('OSS_ACCESS_KEY_SECRET', ''),
  "bucket": os.environ.get('OSS_BUCKET', 'cube-service'),
  "prefix": os.environ.get('OSS_PREFIX', 'videopost'),
  "custom_domain": os.environ.get('OSS_CUSTOM_DOMAIN', '')
}

# API 配置
app.config['API_BASE_URL'] = os.environ.get('API_BASE_URL', 'http://localhost:5000')

# 上传配置
app.config['UPLOAD_FOLDER'] = os.environ.get('UPLOAD_FOLDER', 'uploads')
app.config['ALLOWED_EXTENSIONS'] = os.environ.get('ALLOWED_EXTENSIONS', 'mp4,mov,avi,mkv,jpg,jpeg,png,gif').split(',')
app.config['MAX_CONTENT_LENGTH_MB'] = int(os.environ.get('MAX_CONTENT_LENGTH_MB', '10240'))

# 配置日志
log_level = os.environ.get('LOG_LEVEL', 'INFO')
log_format = os.environ.get('LOG_FORMAT', '%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logging.basicConfig(level=getattr(logging, log_level.upper()), format=log_format)
logger = logging.getLogger(__name__)

app.logger = logger


# 初始化扩展
CORS(app, resources={
    "/*": {
        "origins": ["https://creator.douyin.com", "chrome-extension://*"],  # Allow both frontend and extension origins
        "methods": ["GET", "POST", "OPTIONS"],  # Allowed methods
        "allow_headers": ["Content-Type", "Authorization"],  # Allowed headers
        "supports_credentials": True  # Enable credentials support for session
    }
})

# 导入数据库和模型
from models import db

# 初始化数据库
db.init_app(app)

# 初始化OSS
from utils.oss import oss_uploader
oss_uploader.init_app(app)

# 导入路由
from routes.auth import auth_bp
from routes.appdata import appdata_bp
from routes.medias import medias_bp, media_folders_bp
from routes.text_medias import text_medias_bp, text_media_folders_bp
from routes.tasks import tasks_bp
from routes.stats import stats_bp
from routes.plugin import plugin_bp
from routes.publisher import publisher_bp
from routes.scripts import scripts_bp
from routes.database import database_bp
from routes.generate import generate_bp
from routes.admin import admin_bp
from routes.models import models_bp

# 注册蓝图
app.register_blueprint(auth_bp, url_prefix='/api/auth')
app.register_blueprint(appdata_bp, url_prefix='/api/appdata')
app.register_blueprint(medias_bp, url_prefix='/api/medias')
app.register_blueprint(media_folders_bp)
app.register_blueprint(text_medias_bp, url_prefix='/api/text-medias')
app.register_blueprint(text_media_folders_bp)
app.register_blueprint(tasks_bp, url_prefix='/api/tasks')
app.register_blueprint(stats_bp, url_prefix='/api/stats')
app.register_blueprint(plugin_bp, url_prefix='/api/plugin')
app.register_blueprint(publisher_bp, url_prefix='/api/publisher')
app.register_blueprint(scripts_bp, url_prefix='/api/scripts')
app.register_blueprint(database_bp, url_prefix='/api/database')
app.register_blueprint(generate_bp, url_prefix='/api/generate')
app.register_blueprint(admin_bp, url_prefix='/api/admin')
app.register_blueprint(models_bp, url_prefix='/api/models')


@app.route('/api/health')
def health():
    return jsonify({
        'status': 'ok',
        'message': '视频分发工具运行正常',
        'max_content_length': app.config.get('MAX_CONTENT_LENGTH', '未设置')
    })


# ==================== 多页面路由 ====================
BASEDIR = os.path.abspath(os.path.dirname(__file__))
STATIC_FOLDER = os.path.join(BASEDIR, 'static')


# ==================== 页面路由 ====================

@app.route('/')
def serve_index():
    """首页 - 登录页"""
    return send_from_directory(f'{STATIC_FOLDER}/app', 'index.html')


@app.route('/app/<path:subpath>')
def serve_app_page(subpath):

    file_path = os.path.join(STATIC_FOLDER, 'app', subpath + '.html')
    if os.path.isfile(file_path):
        directory = os.path.dirname(file_path)
        filename = os.path.basename(file_path)
        content = open(file_path, 'r', encoding='utf-8').read()
        
        # 从环境变量获取配置
        base_url = os.environ.get('BASE_URL', 'http://localhost:5000')
        api_base_url = os.environ.get('API_BASE_URL', 'http://localhost:5000/api')
        static_base = f"{base_url}/static/"
        
        # 替换静态资源路径
        content = content.replace('="/static/', f'="{static_base}')
        
        # 注入配置到JavaScript
        config_script = f"""
        <script>
        window.APP_CONFIG = {{
            baseUrl: '{base_url}',
            apiBaseUrl: '{api_base_url}',
            staticBaseUrl: '{static_base}'
        }};
        </script>
        """
        
        # 在</head>前插入配置
        if '</head>' in content:
            content = content.replace('</head>', f'{config_script}\n</head>')
        
        return content
    else:
        return abort(404)


@app.route('/favicon.ico')
def favicon():
    """网站图标"""
    return send_from_directory(STATIC_FOLDER, 'favicon.ico')


# @app.errorhandler(404)
# def not_found(e):
#     """处理404错误"""
#     return jsonify({'msg': '不存在','code':'-1'})

# 初始化数据库
with app.app_context():
    db.create_all()
    # 给老表补齐模型里新增的列（幂等）
    from utils.schema import ensure_schema
    ensure_schema(app)
    print("数据库初始化完成")


if __name__ == '__main__':
    host = os.environ.get('FLASK_HOST', '0.0.0.0')
    port = int(os.environ.get('FLASK_PORT', 5000))
    debug = os.environ.get('FLASK_DEBUG', 'True').lower() == 'true'
    
    # 禁用 debug 模式以避免自动重载中断后台线程
    app.run(host=host, port=port, debug=debug)
