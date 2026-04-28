import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.header import Header
from typing import Optional, Dict, List
from datetime import datetime
import sys
import os

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from config import Config

logger = logging.getLogger(__name__)

class EmailNotifier:
    def __init__(self):
        self.server = None
        self.connected = False
        
    def connect(self) -> bool:
        try:
            if not Config.MAIL_USERNAME or not Config.MAIL_PASSWORD:
                logger.warning('Email credentials not configured')
                return False
            
            if Config.MAIL_USE_SSL:
                self.server = smtplib.SMTP_SSL(Config.MAIL_SERVER, Config.MAIL_PORT)
            else:
                self.server = smtplib.SMTP(Config.MAIL_SERVER, Config.MAIL_PORT)
                if Config.MAIL_USE_TLS:
                    self.server.starttls()
            
            self.server.login(Config.MAIL_USERNAME, Config.MAIL_PASSWORD)
            self.connected = True
            logger.info('Email server connected successfully')
            return True
            
        except Exception as e:
            logger.error(f'Failed to connect to email server: {str(e)}')
            return False
    
    def disconnect(self):
        if self.server and self.connected:
            try:
                self.server.quit()
            except Exception:
                pass
            self.connected = False
    
    def send_email(self, to_email: str, subject: str, content: str, html: bool = False) -> bool:
        if not self.connected and not self.connect():
            logger.error('Cannot send email: not connected to email server')
            return False
        
        try:
            msg = MIMEMultipart()
            msg['From'] = f"{Header('价格比价系统', 'utf-8')} <{Config.MAIL_DEFAULT_SENDER or Config.MAIL_USERNAME}>"
            msg['To'] = to_email
            msg['Subject'] = Header(subject, 'utf-8')
            
            if html:
                msg.attach(MIMEText(content, 'html', 'utf-8'))
            else:
                msg.attach(MIMEText(content, 'plain', 'utf-8'))
            
            self.server.sendmail(
                Config.MAIL_DEFAULT_SENDER or Config.MAIL_USERNAME,
                [to_email],
                msg.as_string()
            )
            
            logger.info(f'Email sent to {to_email}: {subject}')
            return True
            
        except Exception as e:
            logger.error(f'Failed to send email: {str(e)}')
            self.connected = False
            return False
    
    def send_price_alert(self, to_email: str, product_data: Dict) -> bool:
        title = product_data.get('title', '未知商品')
        current_price = product_data.get('current_price')
        target_price = product_data.get('target_price')
        product_url = product_data.get('product_url', '#')
        platform = product_data.get('platform', '')
        platform_name = '京东' if platform == 'jd' else '天猫' if platform == 'tmall' else ''
        
        subject = f'【价格提醒】{title} 已达到目标价格！'
        
        content = f"""
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
                .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
                .header {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 20px; text-align: center; border-radius: 10px 10px 0 0; }}
                .content {{ padding: 20px; background: #f8f9fa; border-radius: 0 0 10px 10px; }}
                .price-box {{ background: white; border-radius: 8px; padding: 15px; margin: 15px 0; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }}
                .current-price {{ font-size: 32px; font-weight: bold; color: #28a745; }}
                .target-price {{ font-size: 18px; color: #6c757d; }}
                .platform-badge {{ display: inline-block; padding: 4px 12px; background: #007bff; color: white; border-radius: 20px; font-size: 14px; }}
                .btn {{ display: inline-block; padding: 12px 30px; background: #28a745; color: white; text-decoration: none; border-radius: 25px; font-weight: bold; }}
                .footer {{ margin-top: 30px; padding-top: 20px; border-top: 1px solid #dee2e6; color: #6c757d; font-size: 12px; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>🎉 价格提醒</h1>
                    <p>您关注的商品已达到目标价格！</p>
                </div>
                <div class="content">
                    <h3>{title}</h3>
                    <div class="platform-badge">{platform_name}</div>
                    
                    <div class="price-box">
                        <div class="current-price">¥{current_price:.2f}</div>
                        <div class="target-price">目标价格：¥{target_price:.2f}</div>
                    </div>
                    
                    <p>
                        <a href="{product_url}" class="btn" style="color: white;">立即去购买 →</a>
                    </p>
                    
                    <div class="footer">
                        <p>此邮件由电商比价系统自动发送，请勿回复。</p>
                        <p>发送时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
                    </div>
                </div>
            </div>
        </body>
        </html>
        """
        
        return self.send_email(to_email, subject, content, html=True)
    
    def send_welcome_email(self, to_email: str, username: str) -> bool:
        subject = f'欢迎加入电商比价系统，{username}！'
        
        content = f"""
        尊敬的 {username}：
        
        欢迎加入电商比价系统！
        
        您可以使用我们的系统：
        - 搜索京东、天猫等平台的商品价格
        - 对比不同平台的商品价格
        - 关注商品并设置价格提醒
        - 查看商品历史价格走势
        
        如有任何问题，请随时联系我们。
        
        此致
        电商比价系统团队
        {datetime.now().strftime('%Y-%m-%d')}
        """
        
        return self.send_email(to_email, subject, content, html=False)


class InAppNotifier:
    def __init__(self, db):
        self.db = db
    
    def create_notification(self, user_id: str, notification_type: str, title: str, message: str, data: Dict = None) -> bool:
        try:
            notification = {
                'user_id': user_id,
                'type': notification_type,
                'title': title,
                'message': message,
                'data': data or {},
                'read': False,
                'created_at': datetime.now(),
                'read_at': None
            }
            
            result = self.db['notifications'].insert_one(notification)
            logger.info(f'Created in-app notification for user {user_id}: {title}')
            return True
            
        except Exception as e:
            logger.error(f'Failed to create in-app notification: {str(e)}')
            return False
    
    def create_price_alert(self, user_id: str, product_data: Dict) -> bool:
        title = product_data.get('title', '未知商品')
        current_price = product_data.get('current_price')
        target_price = product_data.get('target_price')
        
        notification_title = f'{title} 已达到目标价格！'
        notification_message = f'当前价格 ¥{current_price:.2f}，目标价格 ¥{target_price:.2f}'
        
        return self.create_notification(
            user_id=user_id,
            notification_type='price_alert',
            title=notification_title,
            message=notification_message,
            data=product_data
        )
    
    def get_unread_count(self, user_id: str) -> int:
        try:
            return self.db['notifications'].count_documents({
                'user_id': user_id,
                'read': False
            })
        except Exception as e:
            logger.error(f'Failed to get unread count: {str(e)}')
            return 0


class NotificationManager:
    def __init__(self, db):
        self.email_notifier = EmailNotifier()
        self.in_app_notifier = InAppNotifier(db)
    
    def notify_price_alert(self, user_id: str, user_email: Optional[str], product_data: Dict) -> Dict:
        results = {
            'email_sent': False,
            'in_app_created': False
        }
        
        if user_email:
            results['email_sent'] = self.email_notifier.send_price_alert(user_email, product_data)
        
        results['in_app_created'] = self.in_app_notifier.create_price_alert(user_id, product_data)
        
        return results
    
    def cleanup(self):
        self.email_notifier.disconnect()
