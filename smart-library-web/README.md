# Smart Library Web System

A modern, professional web-based library management system built with Flask, HTML, CSS, and JavaScript.

## Features

### Admin Dashboard
- Add, update, delete books
- Issue and return books
- Track student borrowing history
- Automatic fine calculation (100 PKR per day late)
- Search and filter functionality
- Professional UI with animations

### Student Dashboard
- Browse available books
- Borrow books (max 3 per student)
- View borrowing history
- Track fines and due dates
- Search books by title, author, or ID

### Authentication
- Separate login for Admin and Students
- Secure password hashing
- Session management
- Student registration system

## Installation & Setup

1. **Install Python dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Run the application:**
   ```bash
   python app.py
   ```

3. **Access the application:**
   - Open your browser and go to: `http://localhost:5000`

## Default Login Credentials

### Admin Access
- Username: `admin`
- Password: `admin123`
- Role: Admin

### Student Registration
- Students can register themselves with their Student ID
- Format: BS-CS-2023-001, INT-ENG-2023-001, etc.

## Project Structure

```
smart-library-web/
├── app.py                 # Main Flask application
├── database.py           # Original database module (reference)
├── library_gui.py        # Original GUI application (reference)
├── requirements.txt      # Python dependencies
├── templates/           # HTML templates
│   ├── base.html
│   ├── index.html
│   ├── login.html
│   ├── register.html
│   ├── admin_dashboard.html
│   ├── student_dashboard.html
│   └── transactions.html
└── static/             # CSS, JS, and images
    ├── css/
    │   └── style.css
    ├── js/
    │   └── main.js
    └── images/
```

## Key Features Implemented

✅ **Authentication System**
- Admin and Student login
- Secure password hashing
- Session management

✅ **Book Management**
- CRUD operations for books
- Real-time search functionality
- Book availability tracking

✅ **Issue/Return System**
- Book borrowing with due dates
- Automatic fine calculation
- Student borrowing limits (3 books max)

✅ **Professional UI**
- Modern Bootstrap design
- Smooth animations and transitions
- Responsive layout
- Interactive components

✅ **Data Persistence**
- SQLite database integration
- Transaction history tracking
- User management

## Database Schema

### Books Table
- book_id (Primary Key)
- title
- author
- available (1/0)
- issued_to
- issue_date
- due_date

### Users Table
- id (Primary Key)
- username
- password (hashed)
- role (admin/student)
- student_id
- books_borrowed

### Transactions Table
- id (Primary Key)
- book_id
- student_id
- issue_date
- due_date
- return_date
- fine
- status

## Usage Instructions

### For Administrators:
1. Login with admin credentials
2. Add books using the Book Management section
3. Issue books to students using their Student ID
4. Return books and view automatic fine calculations
5. View all transactions and student histories

### For Students:
1. Register with your Student ID
2. Login to access your dashboard
3. Browse and search available books
4. Borrow books (up to 3 at a time)
5. Track your borrowing history and fines

## Technical Features

- **Flask Backend**: RESTful API endpoints
- **SQLite Database**: Lightweight, file-based storage
- **Bootstrap 5**: Modern, responsive UI framework
- **Font Awesome**: Professional icons
- **JavaScript**: Interactive features and AJAX calls
- **CSS Animations**: Smooth transitions and effects
- **Session Management**: Secure user authentication
- **Password Hashing**: Werkzeug security utilities

## Future Enhancements

- Email notifications for due dates
- Book reservation system
- Advanced reporting and analytics
- Barcode scanning integration
- Mobile app development
- Multi-library support

## Support

For any issues or questions, please refer to the code comments or contact the development team.