from flask import Flask, request, render_template_string, redirect, url_for
import mysql.connector
import boto3
import datetime

app = Flask(__name__)

# --- UPDATE THESE WITH YOUR REAL DETAILS ---
DB_HOST = "studentdb.cp68wy844xnh.ap-southeast-1.rds.amazonaws.com"
DB_USER = "admin"
DB_PASS = "password123"
DB_NAME = "studentdb"
SNS_TOPIC_ARN = "arn:aws:sns:ap-southeast-1:300042230379:NewStudentAlert"
S3_BUCKET = "project-logs-nino-31"
AWS_REGION = "ap-southeast-1" # Keeping your region
# -------------------------------------------

# Initialize AWS Clients
s3 = boto3.client('s3', region_name=AWS_REGION)
sns = boto3.client('sns', region_name=AWS_REGION)

# Helper function to get DB connection
def get_db_connection():
    return mysql.connector.connect(host=DB_HOST, user=DB_USER, password=DB_PASS, database=DB_NAME)

# --- HTML TEMPLATES ---
MAIN_HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>Student Roster System</title>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css">
    <style>
        body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background-color: #f4f4f9; color: #333; padding: 20px; }
        .container { max-width: 900px; margin: 0 auto; background: white; padding: 30px; border-radius: 8px; box-shadow: 0 0 10px rgba(0,0,0,0.1); }
        h1 { color: #2c3e50; text-align: center; }
        input, select { padding: 10px; margin: 5px; width: 20%; border: 1px solid #ddd; border-radius: 4px; }
        button { padding: 10px 15px; background-color: #3498db; color: white; border: none; border-radius: 4px; cursor: pointer; }
        button:hover { background-color: #2980b9; }
        
        table { width: 100%; border-collapse: collapse; margin-top: 20px; }
        th, td { padding: 12px; text-align: left; border-bottom: 1px solid #ddd; }
        th { background-color: #2c3e50; color: white; }
        
        .action-btn { margin: 0 5px; cursor: pointer; text-decoration: none; color: white; padding: 5px 10px; border-radius: 4px; }
        .edit-btn { background-color: #f1c40f; }
        .del-btn { background-color: #e74c3c; }
        .search-bar { width: 70%; }
    </style>
    <script>
        function confirmDelete(studentId) {
            let password = prompt("ENTER ADMIN PASSWORD TO DELETE:");
            if (password === "12345") {
                window.location.href = "/delete/" + studentId;
            } else if (password != null) {
                alert("Incorrect Password! Access Denied.");
            }
        }
    </script>
</head>
<body>
    <div class="container">
        <h1>Cloud Computing Final Project</h1>
        
        <h3>Add New Student</h3>
        <form method="POST" action="/add">
            <input type="text" name="name" placeholder="Full Name" required style="width: 22%;">
            <input type="text" name="course" placeholder="Course" required>
            <input type="text" name="year" placeholder="Year" required>
            <input type="text" name="block" placeholder="Block" required>
            <button type="submit"><i class="fas fa-plus"></i> Add</button>
        </form>
        <p style="color: green; text-align: center;">{{ message }}</p>
        <hr>

        <div style="text-align: right;">
            <form method="GET" action="/">
                <input type="text" name="search" class="search-bar" placeholder="Search...">
                <button type="submit"><i class="fas fa-search"></i></button>
            </form>
        </div>

        <table>
            <tr>
                <th>ID</th><th>Name</th><th>Course</th><th>Year</th><th>Block</th><th>Actions</th>
            </tr>
            {% for student in students %}
            <tr>
                <td>{{ student[0] }}</td>
                <td>{{ student[1] }}</td>
                <td>{{ student[2] }}</td>
                <td>{{ student[3] }}</td>
                <td>{{ student[4] }}</td>
                <td>
                    <a href="/edit/{{ student[0] }}" class="action-btn edit-btn"><i class="fas fa-edit"></i></a>
                    <a onclick="confirmDelete({{ student[0] }})" class="action-btn del-btn"><i class="fas fa-trash"></i></a>
                </td>
            </tr>
            {% endfor %}
        </table>
    </div>
</body>
</html>
"""

EDIT_HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>Edit Student</title>
    <style>
        body { font-family: sans-serif; padding: 50px; background-color: #f4f4f9; }
        .container { max-width: 500px; margin: 0 auto; background: white; padding: 30px; border-radius: 8px; box-shadow: 0 0 10px rgba(0,0,0,0.1); }
        input { width: 90%; padding: 10px; margin: 10px 0; display: block; }
        button { padding: 10px 20px; background-color: #2ecc71; color: white; border: none; cursor: pointer; }
        .cancel { background-color: #95a5a6; text-decoration: none; padding: 10px 20px; color: white; display: inline-block; }
    </style>
</head>
<body>
    <div class="container">
        <h2>Edit Student Details</h2>
        <form method="POST">
            <label>Name</label> <input type="text" name="name" value="{{ student[1] }}" required>
            <label>Course</label> <input type="text" name="course" value="{{ student[2] }}" required>
            <label>Year</label> <input type="text" name="year" value="{{ student[3] }}" required>
            <label>Block</label> <input type="text" name="block" value="{{ student[4] }}" required>
            <button type="submit">Update Student</button>
            <a href="/" class="cancel">Cancel</a>
        </form>
    </div>
</body>
</html>
"""

# --- ROUTES ---

@app.route('/', methods=['GET'])
def home():
    search_query = request.args.get('search', '')
    students = []
    message = request.args.get('msg', '') # Get message from redirect if exists
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Ensure Table Exists
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS students (
                id INT AUTO_INCREMENT PRIMARY KEY, 
                name VARCHAR(255), 
                course VARCHAR(50), 
                year VARCHAR(10), 
                block VARCHAR(10)
            )
        """)
        
        if search_query:
            query = "SELECT * FROM students WHERE name LIKE %s OR course LIKE %s OR year LIKE %s OR block LIKE %s"
            param = f"%{search_query}%"
            cursor.execute(query, (param, param, param, param))
        else:
            cursor.execute("SELECT * FROM students")
            
        students = cursor.fetchall()
        conn.close()
    except Exception as e:
        print(f"DB Error: {e}")

    return render_template_string(MAIN_HTML, students=students, message=message)

@app.route('/add', methods=['POST'])
def add_student():
    try:
        name = request.form['name']
        course = request.form['course']
        year = request.form['year']
        block = request.form['block']

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO students (name, course, year, block) VALUES (%s, %s, %s, %s)", (name, course, year, block))
        conn.commit()
        conn.close()

        # SNS & S3 Logic
        log_data = f"Added: {name} ({course}-{year}{block})"
        try:
            s3.put_object(Bucket=S3_BUCKET, Key=f"logs/add_{name}_{datetime.datetime.now().timestamp()}.txt", Body=log_data)
            sns.publish(TopicArn=SNS_TOPIC_ARN, Message=log_data, Subject="Student Added")
        except:
            pass # Don't crash if AWS fails, just continue
            
        return redirect(url_for('home', msg="Student Added Successfully!"))
    except Exception as e:
        return redirect(url_for('home', msg=f"Error: {e}"))

@app.route('/delete/<int:id>')
def delete_student(id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM students WHERE id = %s", (id,))
        conn.commit()
        conn.close()
        return redirect(url_for('home', msg="Student Deleted Successfully!"))
    except Exception as e:
        return redirect(url_for('home', msg=f"Delete Error: {e}"))

@app.route('/edit/<int:id>', methods=['GET', 'POST'])
def edit_student(id):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    if request.method == 'POST':
        # Update the student
        name = request.form['name']
        course = request.form['course']
        year = request.form['year']
        block = request.form['block']
        
        cursor.execute("UPDATE students SET name=%s, course=%s, year=%s, block=%s WHERE id=%s", (name, course, year, block, id))
        conn.commit()
        conn.close()
        return redirect(url_for('home', msg="Student Updated Successfully!"))
        
    else:
        # Get student data to fill the form
        cursor.execute("SELECT * FROM students WHERE id = %s", (id,))
        student = cursor.fetchone()
        conn.close()
        return render_template_string(EDIT_HTML, student=student)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
