# app.py - Enhanced Backend with Email Support

import os
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from pathlib import Path
from dotenv import load_dotenv

from flask import Flask, request, jsonify, Response
from flask_cors import CORS
from flask_mail import Mail, Message
from werkzeug.security import generate_password_hash, check_password_hash
from itsdangerous import URLSafeTimedSerializer, SignatureExpired, BadSignature
import mysql.connector
from mysql.connector import pooling, Error
import jwt
from functools import wraps
import traceback
import threading
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import smtplib

# ===== CONFIGURATION =====
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('portfolio_backend.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class Config:
    # Flask Configuration
    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret-key-change-in-production')
    DEBUG = os.getenv('FLASK_DEBUG', 'False').lower() == 'true'
    
    # Database Configuration
    DB_CONFIG = {
        'host': os.getenv('DB_HOST', 'localhost'),
        'user': os.getenv('DB_USER', 'root'),
        'password': os.getenv('DB_PASSWORD', ''),
        'database': os.getenv('DB_NAME', 'portfolio_db'),
        'port': int(os.getenv('DB_PORT', 3306)),
        'pool_name': 'portfolio_pool',
        'pool_size': 5,
        'pool_reset_session': True
    }
    
    # Email Configuration (for Gmail)
    MAIL_SERVER = os.getenv('MAIL_SERVER', 'smtp.gmail.com')
    MAIL_PORT = int(os.getenv('MAIL_PORT', 587))
    MAIL_USE_TLS = os.getenv('MAIL_USE_TLS', 'True').lower() == 'true'
    MAIL_USE_SSL = os.getenv('MAIL_USE_SSL', 'False').lower() == 'true'
    MAIL_USERNAME = os.getenv('MAIL_USERNAME')  # Your Gmail address
    MAIL_PASSWORD = os.getenv('MAIL_PASSWORD')  # Your Gmail app password
    MAIL_DEFAULT_SENDER = os.getenv('MAIL_DEFAULT_SENDER', MAIL_USERNAME)
    MAIL_MAX_EMAILS = 10
    
    # JWT Configuration
    JWT_SECRET_KEY = os.getenv('JWT_SECRET_KEY', SECRET_KEY)
    JWT_ALGORITHM = 'HS256'
    JWT_EXPIRATION_HOURS = 24
    
    # Contact Form Configuration
    CONTACT_EMAIL_RECIPIENT = os.getenv('CONTACT_EMAIL_RECIPIENT', MAIL_USERNAME)
    RATE_LIMIT_WINDOW = 3600  # 1 hour in seconds
    RATE_LIMIT_MAX_REQUESTS = 5

# ===== FLASK APPLICATION =====
app = Flask(__name__)
app.config.from_object(Config)

# Enable CORS
CORS(app, resources={
    r"/api/*": {
        "origins": ["http://localhost:3000", "http://127.0.0.1:5500", "*"],
        "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        "allow_headers": ["Content-Type", "Authorization"]
    }
})

# Initialize Mail
mail = Mail(app)

# Initialize URL safe serializer for email confirmation
serializer = URLSafeTimedSerializer(app.config['SECRET_KEY'])

# Database connection pool
db_pool = None

def init_database_pool():
    """Initialize database connection pool"""
    global db_pool
    try:
        db_pool = pooling.MySQLConnectionPool(**Config.DB_CONFIG)
        logger.info("Database connection pool initialized successfully")
    except Error as err:
        logger.error(f"Failed to initialize database pool: {err}")
        db_pool = None

def get_db_connection():
    """Get a database connection from the pool"""
    if db_pool is None:
        init_database_pool()
    
    try:
        return db_pool.get_connection()
    except Error as err:
        logger.error(f"Failed to get database connection: {err}")
        return None

# ===== DECORATORS & MIDDLEWARE =====
def token_required(f):
    """Decorator to protect routes with JWT authentication"""
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        
        # Get token from header
        auth_header = request.headers.get('Authorization')
        if auth_header and auth_header.startswith('Bearer '):
            token = auth_header.split(' ')[1]
        
        if not token:
            return jsonify({'error': 'Token is missing'}), 401
        
        try:
            # Decode token
            data = jwt.decode(token, Config.JWT_SECRET_KEY, algorithms=[Config.JWT_ALGORITHM])
            current_user = {
                'id': data['user_id'],
                'email': data['email'],
                'username': data.get('username', '')
            }
        except jwt.ExpiredSignatureError:
            return jsonify({'error': 'Token has expired'}), 401
        except jwt.InvalidTokenError:
            return jsonify({'error': 'Invalid token'}), 401
        
        return f(current_user, *args, **kwargs)
    
    return decorated

def rate_limit(max_requests, window_seconds):
    """Simple rate limiting decorator"""
    requests = {}
    
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            now = datetime.now().timestamp()
            ip = request.remote_addr
            endpoint = request.endpoint
            
            key = f"{ip}:{endpoint}"
            
            if key not in requests:
                requests[key] = []
            
            # Remove old requests
            requests[key] = [req_time for req_time in requests[key] 
                           if now - req_time < window_seconds]
            
            # Check rate limit
            if len(requests[key]) >= max_requests:
                return jsonify({'error': 'Rate limit exceeded'}), 429
            
            # Add current request
            requests[key].append(now)
            
            return f(*args, **kwargs)
        
        return decorated
    
    return decorator

# ===== EMAIL SERVICES =====
class EmailService:
    """Email service for sending notifications"""
    
    @staticmethod
    def send_email(to: str, subject: str, template: str, **kwargs) -> bool:
        """Send an email using Flask-Mail"""
        try:
            msg = Message(
                subject=subject,
                recipients=[to],
                html=template.format(**kwargs),
                sender=app.config['MAIL_DEFAULT_SENDER']
            )
            
            # Send email in background thread
            thread = threading.Thread(target=EmailService._send_async_email, args=(app, msg))
            thread.start()
            
            logger.info(f"Email sent to {to} with subject: {subject}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send email: {str(e)}")
            return False
    
    @staticmethod
    def _send_async_email(app_context, msg):
        """Send email asynchronously"""
        with app_context.app_context():
            try:
                mail.send(msg)
            except Exception as e:
                logger.error(f"Async email sending failed: {str(e)}")
    
    @staticmethod
    def send_contact_notification(name: str, email: str, subject: str, message: str, ip_address: str) -> bool:
        """Send contact form notification to admin"""
        template = """
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
                .container { max-width: 600px; margin: 0 auto; padding: 20px; }
                .header { background: linear-gradient(135deg, #00d9ff, #6c63ff); color: white; padding: 20px; text-align: center; }
                .content { background: #f9f9f9; padding: 20px; border-radius: 5px; }
                .field { margin-bottom: 15px; }
                .field-label { font-weight: bold; color: #666; }
                .field-value { color: #333; }
                .footer { margin-top: 30px; padding-top: 20px; border-top: 1px solid #eee; color: #666; font-size: 0.9em; }
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>New Contact Message</h1>
                    <p>From your portfolio website</p>
                </div>
                <div class="content">
                    <div class="field">
                        <div class="field-label">Name:</div>
                        <div class="field-value">{name}</div>
                    </div>
                    <div class="field">
                        <div class="field-label">Email:</div>
                        <div class="field-value"><a href="mailto:{email}">{email}</a></div>
                    </div>
                    <div class="field">
                        <div class="field-label">Subject:</div>
                        <div class="field-value">{subject}</div>
                    </div>
                    <div class="field">
                        <div class="field-label">Message:</div>
                        <div class="field-value" style="white-space: pre-wrap;">{message}</div>
                    </div>
                    <div class="field">
                        <div class="field-label">IP Address:</div>
                        <div class="field-value">{ip_address}</div>
                    </div>
                    <div class="field">
                        <div class="field-label">Timestamp:</div>
                        <div class="field-value">{timestamp}</div>
                    </div>
                </div>
                <div class="footer">
                    <p>This message was sent from your portfolio contact form.</p>
                    <p>Time: {timestamp}</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        return EmailService.send_email(
            to=Config.CONTACT_EMAIL_RECIPIENT,
            subject=f"Portfolio Contact: {subject}",
            template=template,
            name=name,
            email=email,
            subject=subject,
            message=message,
            ip_address=ip_address,
            timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )
    
    @staticmethod
    def send_confirmation_email(user_email: str, name: str) -> bool:
        """Send confirmation email to user"""
        template = """
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
                .container { max-width: 600px; margin: 0 auto; padding: 20px; }
                .header { background: linear-gradient(135deg, #00d9ff, #6c63ff); color: white; padding: 20px; text-align: center; }
                .content { background: #f9f9f9; padding: 20px; border-radius: 5px; }
                .button { display: inline-block; padding: 12px 24px; background: linear-gradient(135deg, #00d9ff, #6c63ff); color: white; text-decoration: none; border-radius: 5px; margin: 20px 0; }
                .footer { margin-top: 30px; padding-top: 20px; border-top: 1px solid #eee; color: #666; font-size: 0.9em; }
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>Thank You for Contacting Me!</h1>
                </div>
                <div class="content">
                    <p>Hi {name},</p>
                    <p>Thank you for reaching out through my portfolio website. I have received your message and will get back to you as soon as possible.</p>
                    <p>Here's a summary of your inquiry:</p>
                    <ul>
                        <li><strong>Name:</strong> {name}</li>
                        <li><strong>Email:</strong> {email}</li>
                        <li><strong>Time:</strong> {timestamp}</li>
                    </ul>
                    <p>I typically respond within 24-48 hours. If you have any urgent inquiries, please don't hesitate to connect with me on LinkedIn.</p>
                    <p>Best regards,</p>
                    <p><strong>Kartik Choube</strong><br>
                    Software Engineer & AI Enthusiast</p>
                </div>
                <div class="footer">
                    <p>This is an automated confirmation email. Please do not reply to this message.</p>
                    <p>Time: {timestamp}</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        return EmailService.send_email(
            to=user_email,
            subject="Thank You for Contacting Me!",
            template=template,
            name=name,
            email=user_email,
            timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )

# ===== DATABASE MODELS =====
class DatabaseManager:
    """Database manager for all CRUD operations"""
    
    @staticmethod
    def initialize_tables():
        """Create necessary tables if they don't exist"""
        connection = get_db_connection()
        if not connection:
            logger.error("Failed to connect to database for initialization")
            return False
        
        try:
            cursor = connection.cursor()
            
            # Tasks table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    description TEXT NOT NULL,
                    date DATE NOT NULL,
                    completed BOOLEAN DEFAULT FALSE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    INDEX idx_date (date),
                    INDEX idx_completed (completed),
                    INDEX idx_date_completed (date, completed)
                )
            """)
            
            # Contact messages table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS contact_messages (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(255) NOT NULL,
                    email VARCHAR(255) NOT NULL,
                    subject VARCHAR(500) NOT NULL,
                    message TEXT NOT NULL,
                    ip_address VARCHAR(45),
                    user_agent TEXT,
                    read_status BOOLEAN DEFAULT FALSE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_email (email),
                    INDEX idx_created_at (created_at),
                    INDEX idx_read_status (read_status)
                )
            """)
            
            # Users table (for future authentication)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    username VARCHAR(255) UNIQUE NOT NULL,
                    email VARCHAR(255) UNIQUE NOT NULL,
                    password_hash VARCHAR(255) NOT NULL,
                    is_admin BOOLEAN DEFAULT FALSE,
                    is_active BOOLEAN DEFAULT TRUE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    INDEX idx_email (email),
                    INDEX idx_username (username),
                    INDEX idx_is_active (is_active)
                )
            """)
            
            # Email logs table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS email_logs (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    recipient VARCHAR(255) NOT NULL,
                    subject VARCHAR(500) NOT NULL,
                    status ENUM('sent', 'failed', 'pending') DEFAULT 'pending',
                    error_message TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_status (status),
                    INDEX idx_created_at (created_at)
                )
            """)
            
            connection.commit()
            logger.info("Database tables initialized successfully")
            return True
            
        except Error as err:
            logger.error(f"Database initialization error: {err}")
            return False
        finally:
            if connection.is_connected():
                cursor.close()
                connection.close()
    
    @staticmethod
    def create_task(task_data: Dict) -> Optional[Dict]:
        """Create a new task"""
        connection = get_db_connection()
        if not connection:
            return None
        
        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute("""
                INSERT INTO tasks (description, date, completed)
                VALUES (%s, %s, %s)
            """, (task_data['description'], task_data['date'], task_data.get('completed', False)))
            
            task_id = cursor.lastrowid
            connection.commit()
            
            # Get the created task
            cursor.execute("SELECT * FROM tasks WHERE id = %s", (task_id,))
            task = cursor.fetchone()
            
            return task
            
        except Error as err:
            logger.error(f"Error creating task: {err}")
            return None
        finally:
            if connection.is_connected():
                cursor.close()
                connection.close()
    
    @staticmethod
    def get_tasks(date: Optional[str] = None) -> List[Dict]:
        """Get tasks, optionally filtered by date"""
        connection = get_db_connection()
        if not connection:
            return []
        
        try:
            cursor = connection.cursor(dictionary=True)
            
            if date:
                cursor.execute("""
                    SELECT * FROM tasks 
                    WHERE date = %s 
                    ORDER BY created_at DESC
                """, (date,))
            else:
                cursor.execute("SELECT * FROM tasks ORDER BY date DESC, created_at DESC")
            
            tasks = cursor.fetchall()
            return tasks
            
        except Error as err:
            logger.error(f"Error getting tasks: {err}")
            return []
        finally:
            if connection.is_connected():
                cursor.close()
                connection.close()
    
    @staticmethod
    def update_task(task_id: int, completed: bool) -> bool:
        """Update task completion status"""
        connection = get_db_connection()
        if not connection:
            return False
        
        try:
            cursor = connection.cursor()
            cursor.execute("""
                UPDATE tasks 
                SET completed = %s 
                WHERE id = %s
            """, (completed, task_id))
            
            connection.commit()
            return cursor.rowcount > 0
            
        except Error as err:
            logger.error(f"Error updating task: {err}")
            return False
        finally:
            if connection.is_connected():
                cursor.close()
                connection.close()
    
    @staticmethod
    def delete_task(task_id: int) -> bool:
        """Delete a task"""
        connection = get_db_connection()
        if not connection:
            return False
        
        try:
            cursor = connection.cursor()
            cursor.execute("DELETE FROM tasks WHERE id = %s", (task_id,))
            
            connection.commit()
            return cursor.rowcount > 0
            
        except Error as err:
            logger.error(f"Error deleting task: {err}")
            return False
        finally:
            if connection.is_connected():
                cursor.close()
                connection.close()
    
    @staticmethod
    def save_contact_message(message_data: Dict) -> Optional[int]:
        """Save contact message to database"""
        connection = get_db_connection()
        if not connection:
            return None
        
        try:
            cursor = connection.cursor()
            cursor.execute("""
                INSERT INTO contact_messages (name, email, subject, message, ip_address, user_agent)
                VALUES (%s, %s, %s, %s, %s, %s)
            """, (
                message_data['name'],
                message_data['email'],
                message_data['subject'],
                message_data['message'],
                message_data.get('ip_address'),
                message_data.get('user_agent')
            ))
            
            message_id = cursor.lastrowid
            connection.commit()
            return message_id
            
        except Error as err:
            logger.error(f"Error saving contact message: {err}")
            return None
        finally:
            if connection.is_connected():
                cursor.close()
                connection.close()
    
    @staticmethod
    def get_task_history(days: int = 30) -> List[Dict]:
        """Get task completion history"""
        connection = get_db_connection()
        if not connection:
            return []
        
        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute("""
                SELECT
                    date,
                    COUNT(*) as total_tasks,
                    SUM(CASE WHEN completed THEN 1 ELSE 0 END) as completed_tasks,
                    CASE
                        WHEN SUM(CASE WHEN completed THEN 1 ELSE 0 END) > 0 THEN TRUE
                        ELSE FALSE
                    END as day_completed
                FROM tasks
                WHERE date >= DATE_SUB(CURDATE(), INTERVAL %s DAY)
                GROUP BY date
                ORDER BY date DESC
            """, (days,))
            
            history = cursor.fetchall()
            return history
            
        except Error as err:
            logger.error(f"Error getting task history: {err}")
            return []
        finally:
            if connection.is_connected():
                cursor.close()
                connection.close()
    
    @staticmethod
    def get_streak_stats() -> Dict:
        """Calculate streak statistics"""
        connection = get_db_connection()
        if not connection:
            return {}
        
        try:
            cursor = connection.cursor(dictionary=True)
            
            # Get streak (consecutive days with completed tasks)
            cursor.execute("""
                WITH completed_dates AS (
                    SELECT DISTINCT date
                    FROM tasks
                    WHERE completed = TRUE
                    ORDER BY date DESC
                ),
                streaks AS (
                    SELECT
                        date,
                        DATE_SUB(date, INTERVAL ROW_NUMBER() OVER (ORDER BY date) DAY) as streak_group
                    FROM completed_dates
                )
                SELECT COUNT(*) as streak
                FROM streaks
                WHERE streak_group = (
                    SELECT streak_group
                    FROM streaks
                    WHERE date = CURDATE()
                )
            """)
            
            streak_result = cursor.fetchone()
            streak = streak_result['streak'] if streak_result else 0
            
            # Get weekly stats
            cursor.execute("""
                SELECT COUNT(DISTINCT date) as active_days
                FROM tasks
                WHERE date >= DATE_SUB(CURDATE(), INTERVAL 7 DAY)
                AND completed = TRUE
            """)
            
            week_stats = cursor.fetchone()
            
            # Get today's stats
            cursor.execute("""
                SELECT 
                    COUNT(*) as total_tasks,
                    SUM(CASE WHEN completed THEN 1 ELSE 0 END) as completed_tasks
                FROM tasks
                WHERE date = CURDATE()
            """)
            
            today_stats = cursor.fetchone()
            
            return {
                'streak': streak,
                'week_active_days': week_stats['active_days'] if week_stats else 0,
                'today_tasks': today_stats['total_tasks'] if today_stats else 0,
                'today_completed': today_stats['completed_tasks'] if today_stats else 0,
                'longest_streak': 21  # This would require more complex calculation
            }
            
        except Error as err:
            logger.error(f"Error getting streak stats: {err}")
            return {}
        finally:
            if connection.is_connected():
                cursor.close()
                connection.close()

# ===== API ROUTES =====
@app.route('/')
def index():
    """Home endpoint with API documentation"""
    return jsonify({
        'message': 'Kartik Choube Portfolio API',
        'version': '2.0.0',
        'status': 'running',
        'documentation': {
            'endpoints': {
                'tasks': {
                    'GET /api/tasks': 'Get all tasks or filtered by date',
                    'POST /api/tasks': 'Create a new task',
                    'PUT /api/tasks/<id>/complete': 'Mark task as complete',
                    'DELETE /api/tasks/<id>': 'Delete a task'
                },
                'stats': {
                    'GET /api/stats/streak': 'Get streak statistics',
                    'GET /api/tasks/history': 'Get task history'
                },
                'contact': {
                    'POST /api/contact': 'Submit contact form'
                },
                'auth': {
                    'POST /api/auth/register': 'Register new user',
                    'POST /api/auth/login': 'User login',
                    'GET /api/auth/profile': 'Get user profile (protected)'
                }
            }
        },
        'timestamp': datetime.now().isoformat()
    })

# ===== TASK MANAGEMENT ENDPOINTS =====
@app.route('/api/tasks', methods=['GET'])
def get_tasks():
    """Get tasks, optionally filtered by date"""
    try:
        date = request.args.get('date')
        tasks = DatabaseManager.get_tasks(date)
        
        # Convert datetime objects to strings
        for task in tasks:
            if 'created_at' in task and task['created_at']:
                task['created_at'] = task['created_at'].isoformat()
            if 'date' in task and task['date']:
                task['date'] = task['date'].isoformat()
        
        return jsonify({
            'success': True,
            'data': tasks,
            'count': len(tasks),
            'timestamp': datetime.now().isoformat()
        })
        
    except Exception as e:
        logger.error(f"Error in get_tasks: {str(e)}")
        return jsonify({
            'success': False,
            'error': 'Failed to fetch tasks',
            'timestamp': datetime.now().isoformat()
        }), 500

@app.route('/api/tasks', methods=['POST'])
@rate_limit(max_requests=10, window_seconds=60)
def create_task():
    """Create a new task"""
    try:
        data = request.get_json()
        
        if not data or 'description' not in data:
            return jsonify({
                'success': False,
                'error': 'Task description is required',
                'timestamp': datetime.now().isoformat()
            }), 400
        
        # Validate description
        description = data.get('description', '').strip()
        if len(description) < 2 or len(description) > 500:
            return jsonify({
                'success': False,
                'error': 'Description must be between 2 and 500 characters',
                'timestamp': datetime.now().isoformat()
            }), 400
        
        # Prepare task data
        task_data = {
            'description': description,
            'date': data.get('date', datetime.now().date().isoformat()),
            'completed': data.get('completed', False)
        }
        
        # Create task
        task = DatabaseManager.create_task(task_data)
        
        if not task:
            return jsonify({
                'success': False,
                'error': 'Failed to create task',
                'timestamp': datetime.now().isoformat()
            }), 500
        
        # Convert datetime to string
        if task.get('created_at'):
            task['created_at'] = task['created_at'].isoformat()
        if task.get('date'):
            task['date'] = task['date'].isoformat()
        
        return jsonify({
            'success': True,
            'data': task,
            'message': 'Task created successfully',
            'timestamp': datetime.now().isoformat()
        }), 201
        
    except Exception as e:
        logger.error(f"Error in create_task: {str(e)}")
        return jsonify({
            'success': False,
            'error': 'Failed to create task',
            'timestamp': datetime.now().isoformat()
        }), 500

@app.route('/api/tasks/<int:task_id>', methods=['DELETE'])
def delete_task(task_id):
    """Delete a task by ID"""
    try:
        success = DatabaseManager.delete_task(task_id)
        
        if not success:
            return jsonify({
                'success': False,
                'error': 'Task not found',
                'timestamp': datetime.now().isoformat()
            }), 404
        
        return jsonify({
            'success': True,
            'message': 'Task deleted successfully',
            'timestamp': datetime.now().isoformat()
        })
        
    except Exception as e:
        logger.error(f"Error in delete_task: {str(e)}")
        return jsonify({
            'success': False,
            'error': 'Failed to delete task',
            'timestamp': datetime.now().isoformat()
        }), 500

@app.route('/api/tasks/<int:task_id>/complete', methods=['PUT'])
def complete_task(task_id):
    """Mark a task as completed"""
    try:
        success = DatabaseManager.update_task(task_id, True)
        
        if not success:
            return jsonify({
                'success': False,
                'error': 'Task not found',
                'timestamp': datetime.now().isoformat()
            }), 404
        
        return jsonify({
            'success': True,
            'message': 'Task marked as completed',
            'timestamp': datetime.now().isoformat()
        })
        
    except Exception as e:
        logger.error(f"Error in complete_task: {str(e)}")
        return jsonify({
            'success': False,
            'error': 'Failed to update task',
            'timestamp': datetime.now().isoformat()
        }), 500

# ===== STATISTICS ENDPOINTS =====
@app.route('/api/tasks/history', methods=['GET'])
def get_task_history():
    """Get task completion history"""
    try:
        days = int(request.args.get('days', 30))
        history = DatabaseManager.get_task_history(days)
        
        # Convert date objects to strings
        for item in history:
            if 'date' in item and item['date']:
                item['date'] = item['date'].isoformat()
        
        return jsonify({
            'success': True,
            'data': history,
            'count': len(history),
            'timestamp': datetime.now().isoformat()
        })
        
    except Exception as e:
        logger.error(f"Error in get_task_history: {str(e)}")
        return jsonify({
            'success': False,
            'error': 'Failed to fetch history',
            'timestamp': datetime.now().isoformat()
        }), 500

@app.route('/api/stats/streak', methods=['GET'])
def get_streak_stats():
    """Get streak statistics"""
    try:
        stats = DatabaseManager.get_streak_stats()
        
        return jsonify({
            'success': True,
            'data': stats,
            'timestamp': datetime.now().isoformat()
        })
        
    except Exception as e:
        logger.error(f"Error in get_streak_stats: {str(e)}")
        return jsonify({
            'success': False,
            'error': 'Failed to fetch statistics',
            'timestamp': datetime.now().isoformat()
        }), 500

# ===== CONTACT FORM ENDPOINT =====
@app.route('/api/contact', methods=['POST'])
@rate_limit(max_requests=Config.RATE_LIMIT_MAX_REQUESTS, 
           window_seconds=Config.RATE_LIMIT_WINDOW)
def submit_contact():
    """Handle contact form submissions with email notification"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({
                'success': False,
                'error': 'No data provided',
                'timestamp': datetime.now().isoformat()
            }), 400
        
        # Validate required fields
        required_fields = ['name', 'email', 'subject', 'message']
        for field in required_fields:
            if not data.get(field):
                return jsonify({
                    'success': False,
                    'error': f'{field.capitalize()} is required',
                    'timestamp': datetime.now().isoformat()
                }), 400
        
        name = data['name'].strip()
        email = data['email'].strip()
        subject = data['subject'].strip()
        message = data['message'].strip()
        
        # Validate email format
        if not EmailService._validate_email(email):
            return jsonify({
                'success': False,
                'error': 'Invalid email address',
                'timestamp': datetime.now().isoformat()
            }), 400
        
        # Validate lengths
        if len(name) > 100:
            return jsonify({
                'success': False,
                'error': 'Name too long (max 100 characters)',
                'timestamp': datetime.now().isoformat()
            }), 400
        
        if len(subject) > 200:
            return jsonify({
                'success': False,
                'error': 'Subject too long (max 200 characters)',
                'timestamp': datetime.now().isoformat()
            }), 400
        
        if len(message) > 2000:
            return jsonify({
                'success': False,
                'error': 'Message too long (max 2000 characters)',
                'timestamp': datetime.now().isoformat()
            }), 400
        
        # Prepare message data
        message_data = {
            'name': name,
            'email': email,
            'subject': subject,
            'message': message,
            'ip_address': request.remote_addr,
            'user_agent': request.headers.get('User-Agent')
        }
        
        # Save to database
        message_id = DatabaseManager.save_contact_message(message_data)
        
        if not message_id:
            logger.warning(f"Failed to save contact message from {email}")
        
        # Send email notifications
        email_sent = False
        confirmation_sent = False
        
        if Config.MAIL_USERNAME and Config.MAIL_PASSWORD:
            try:
                # Send notification to admin
                email_sent = EmailService.send_contact_notification(
                    name, email, subject, message, request.remote_addr
                )
                
                # Send confirmation to user
                confirmation_sent = EmailService.send_confirmation_email(email, name)
                
            except Exception as email_error:
                logger.error(f"Email sending failed: {str(email_error)}")
        
        # Prepare response
        response_data = {
            'success': True,
            'message': 'Thank you for your message! I will get back to you soon.',
            'data': {
                'message_id': message_id,
                'email_sent': email_sent,
                'confirmation_sent': confirmation_sent
            },
            'timestamp': datetime.now().isoformat()
        }
        
        logger.info(f"Contact form submitted: {name} <{email}> - {subject}")
        return jsonify(response_data), 201
        
    except Exception as e:
        logger.error(f"Error in submit_contact: {str(e)}\n{traceback.format_exc()}")
        return jsonify({
            'success': False,
            'error': 'Failed to submit message',
            'timestamp': datetime.now().isoformat()
        }), 500

# ===== AUTHENTICATION ENDPOINTS =====
@app.route('/api/auth/register', methods=['POST'])
@rate_limit(max_requests=5, window_seconds=3600)
def register_user():
    """Register a new user (optional feature)"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({
                'success': False,
                'error': 'No data provided',
                'timestamp': datetime.now().isoformat()
            }), 400
        
        username = data.get('username', '').strip()
        email = data.get('email', '').strip()
        password = data.get('password', '').strip()
        
        # Validation
        if not username or not email or not password:
            return jsonify({
                'success': False,
                'error': 'All fields are required',
                'timestamp': datetime.now().isoformat()
            }), 400
        
        if len(username) < 3 or len(username) > 50:
            return jsonify({
                'success': False,
                'error': 'Username must be between 3 and 50 characters',
                'timestamp': datetime.now().isoformat()
            }), 400
        
        if not EmailService._validate_email(email):
            return jsonify({
                'success': False,
                'error': 'Invalid email address',
                'timestamp': datetime.now().isoformat()
            }), 400
        
        if len(password) < 6:
            return jsonify({
                'success': False,
                'error': 'Password must be at least 6 characters',
                'timestamp': datetime.now().isoformat()
            }), 400
        
        # Check if user already exists
        connection = get_db_connection()
        if connection:
            try:
                cursor = connection.cursor(dictionary=True)
                cursor.execute("SELECT id FROM users WHERE email = %s OR username = %s", 
                             (email, username))
                if cursor.fetchone():
                    return jsonify({
                        'success': False,
                        'error': 'User already exists',
                        'timestamp': datetime.now().isoformat()
                    }), 409
            finally:
                if connection.is_connected():
                    cursor.close()
                    connection.close()
        
        # Hash password
        password_hash = generate_password_hash(password)
        
        # Save user to database
        connection = get_db_connection()
        if connection:
            try:
                cursor = connection.cursor()
                cursor.execute("""
                    INSERT INTO users (username, email, password_hash)
                    VALUES (%s, %s, %s)
                """, (username, email, password_hash))
                connection.commit()
            finally:
                if connection.is_connected():
                    cursor.close()
                    connection.close()
        
        # Generate JWT token
        token = jwt.encode({
            'user_id': 1,  # Would be actual user ID from database
            'email': email,
            'username': username,
            'exp': datetime.utcnow() + timedelta(hours=Config.JWT_EXPIRATION_HOURS)
        }, Config.JWT_SECRET_KEY, algorithm=Config.JWT_ALGORITHM)
        
        return jsonify({
            'success': True,
            'message': 'Registration successful',
            'data': {
                'token': token,
                'user': {
                    'username': username,
                    'email': email
                }
            },
            'timestamp': datetime.now().isoformat()
        }), 201
        
    except Exception as e:
        logger.error(f"Error in register_user: {str(e)}")
        return jsonify({
            'success': False,
            'error': 'Registration failed',
            'timestamp': datetime.now().isoformat()
        }), 500

@app.route('/api/auth/login', methods=['POST'])
@rate_limit(max_requests=10, window_seconds=3600)
def login_user():
    """User login (optional feature)"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({
                'success': False,
                'error': 'No data provided',
                'timestamp': datetime.now().isoformat()
            }), 400
        
        email = data.get('email', '').strip()
        password = data.get('password', '').strip()
        
        if not email or not password:
            return jsonify({
                'success': False,
                'error': 'Email and password required',
                'timestamp': datetime.now().isoformat()
            }), 400
        
        # For demo purposes, use hardcoded credentials
        # In production, verify against database
        if email == "demo@example.com" and password == "demo123":
            token = jwt.encode({
                'user_id': 1,
                'email': email,
                'username': 'demo_user',
                'exp': datetime.utcnow() + timedelta(hours=Config.JWT_EXPIRATION_HOURS)
            }, Config.JWT_SECRET_KEY, algorithm=Config.JWT_ALGORITHM)
            
            return jsonify({
                'success': True,
                'message': 'Login successful',
                'data': {
                    'token': token,
                    'user': {
                        'id': 1,
                        'username': 'demo_user',
                        'email': email
                    }
                },
                'timestamp': datetime.now().isoformat()
            })
        
        return jsonify({
            'success': False,
            'error': 'Invalid credentials',
            'timestamp': datetime.now().isoformat()
        }), 401
        
    except Exception as e:
        logger.error(f"Error in login_user: {str(e)}")
        return jsonify({
            'success': False,
            'error': 'Login failed',
            'timestamp': datetime.now().isoformat()
        }), 500

@app.route('/api/auth/profile', methods=['GET'])
@token_required
def get_user_profile(current_user):
    """Get user profile (protected)"""
    return jsonify({
        'success': True,
        'data': {
            'user': current_user
        },
        'timestamp': datetime.now().isoformat()
    })

# ===== ERROR HANDLERS =====
@app.errorhandler(404)
def not_found(error):
    return jsonify({
        'success': False,
        'error': 'Endpoint not found',
        'timestamp': datetime.now().isoformat()
    }), 404

@app.errorhandler(405)
def method_not_allowed(error):
    return jsonify({
        'success': False,
        'error': 'Method not allowed',
        'timestamp': datetime.now().isoformat()
    }), 405

@app.errorhandler(429)
def rate_limit_exceeded(error):
    return jsonify({
        'success': False,
        'error': 'Rate limit exceeded. Please try again later.',
        'timestamp': datetime.now().isoformat()
    }), 429

@app.errorhandler(500)
def internal_server_error(error):
    logger.error(f"Internal server error: {error}")
    return jsonify({
        'success': False,
        'error': 'Internal server error',
        'timestamp': datetime.now().isoformat()
    }), 500

# ===== HEALTH CHECK =====
@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint for monitoring"""
    try:
        # Check database connection
        db_status = False
        connection = get_db_connection()
        if connection:
            db_status = True
            if connection.is_connected():
                connection.close()
        
        # Check email configuration
        email_status = bool(Config.MAIL_USERNAME and Config.MAIL_PASSWORD)
        
        return jsonify({
            'status': 'healthy',
            'timestamp': datetime.now().isoformat(),
            'services': {
                'database': db_status,
                'email': email_status,
                'api': True
            },
            'version': '2.0.0'
        })
        
    except Exception as e:
        logger.error(f"Health check failed: {str(e)}")
        return jsonify({
            'status': 'unhealthy',
            'timestamp': datetime.now().isoformat(),
            'error': str(e)
        }), 500

# ===== APPLICATION STARTUP =====
def create_app():
    """Application factory function"""
    # Initialize database pool
    init_database_pool()
    
    # Initialize database tables
    DatabaseManager.initialize_tables()
    
    logger.info("Portfolio backend application initialized successfully")
    return app

if __name__ == '__main__':
    # Create application
    app = create_app()
    
    # Run the application
    port = int(os.getenv('PORT', 5000))
    host = os.getenv('HOST', '0.0.0.0')
    
    logger.info(f"Starting server on {host}:{port}")
    app.run(host=host, port=port, debug=Config.DEBUG)