from app.db.database import check_database_connection

if check_database_connection():
    print("Database connected successfully!")
