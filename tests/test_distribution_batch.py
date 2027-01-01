# -*- coding: utf-8 -*-
"""视频 -> 多平台分发任务的最小回归测试。"""
import os
import tempfile
import unittest

_DB_FD, _DB_PATH = tempfile.mkstemp(prefix='video-dist-test-', suffix='.db')
os.close(_DB_FD)
os.environ['DATABASE_URL'] = f'sqlite:///{_DB_PATH}'
os.environ['OSS_ENABLED'] = 'false'
os.environ['FLASK_DEBUG'] = 'false'

from app import app  # noqa: E402
from models import DistributeTask, Media, PlatformVideo, User, db  # noqa: E402
from routes.auth import generate_token  # noqa: E402


class DistributionBatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = app
        cls.client = app.test_client()
        with app.app_context():
            user = User(phone='13800000001', nickname='分发测试', role='admin')
            user.set_password('123456')
            db.session.add(user)
            db.session.flush()
            media = Media(
                user_id=user.id,
                title='测试成片',
                description='这是一条用于验证多平台分发的视频。',
                media_type='video',
                file_ext='mp4',
                oss_url='https://example.com/test.mp4',
                file_size=1024,
                status='ready',
            )
            db.session.add(media)
            db.session.commit()
            cls.user_id = user.id
            cls.media_id = media.id
            cls.token = generate_token(user.id)

    @classmethod
    def tearDownClass(cls):
        with app.app_context():
            db.session.query(PlatformVideo).delete()
            db.session.query(DistributeTask).delete()
            db.session.query(Media).delete()
            db.session.query(User).delete()
            db.session.commit()
        try:
            os.remove(_DB_PATH)
        except OSError:
            pass

    def headers(self):
        return {'Authorization': f'Bearer {self.token}'}

    def test_preview_and_create_batch(self):
        preview = self.client.post('/api/tasks/preview-copy', json={
            'media_id': self.media_id,
            'platforms': ['douyin', 'xiaohongshu'],
            'tags': ['AI视频', '测试'],
        }, headers=self.headers())
        self.assertEqual(preview.get_json()['code'], 0, preview.get_data(as_text=True))
        copies = preview.get_json()['data']['copies']
        self.assertIn('douyin', copies)
        self.assertIn('xiaohongshu', copies)
        self.assertLessEqual(len(copies['xiaohongshu']['title']), 20)

        created = self.client.post('/api/tasks', json={
            'media_id': self.media_id,
            'platforms': ['douyin', 'xiaohongshu'],
            'tags': ['AI视频', '测试'],
        }, headers=self.headers())
        payload = created.get_json()
        self.assertEqual(payload['code'], 0, payload)
        self.assertEqual(len(payload['data']['tasks']), 2)
        batch_id = payload['data']['batch_id']

        listed = self.client.get(f'/api/tasks?batch_id={batch_id}', headers=self.headers())
        tasks = listed.get_json()['data']
        self.assertEqual({task['platform'] for task in tasks}, {'douyin', 'xiaohongshu'})
        self.assertTrue(all(task['payload']['publish_url'] for task in tasks))

        douyin_task = next(task for task in tasks if task['platform'] == 'douyin')
        claim = self.client.post(f"/api/tasks/{douyin_task['id']}/claim", json={}, headers=self.headers())
        self.assertEqual(claim.get_json()['code'], 0, claim.get_data(as_text=True))
        self.assertEqual(claim.get_json()['data']['task']['status'], 'processing')

        report = self.client.post(f"/api/plugin/task/report", json={
            'task_id': douyin_task['id'],
            'status': 'success',
            'item_id': 'dy-item-1',
            'platform_url': 'https://www.douyin.com/video/dy-item-1',
        }, headers=self.headers())
        self.assertEqual(report.get_json()['code'], 0, report.get_data(as_text=True))

        with app.app_context():
            task = db.session.get(DistributeTask, douyin_task['id'])
            self.assertEqual(task.status, 'success')
            self.assertEqual(task.platform_item_id, 'dy-item-1')
            self.assertTrue(db.session.query(PlatformVideo).filter_by(item_id='dy-item-1').first())

    def test_missing_video_file_blocks_create(self):
        with app.app_context():
            user = db.session.get(User, self.user_id)
            media = Media(
                user_id=user.id,
                title='只有工程没有文件',
                media_type='video',
                file_ext='mp4',
                status='draft',
            )
            db.session.add(media)
            db.session.commit()
            missing_id = media.id

        result = self.client.post('/api/tasks', json={
            'media_id': missing_id,
            'platforms': ['douyin'],
        }, headers=self.headers())
        payload = result.get_json()
        self.assertNotEqual(payload['code'], 0)
        self.assertTrue(payload['data'].get('render_required'))


if __name__ == '__main__':
    unittest.main()
