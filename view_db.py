import sqlite3


def view_database():
    try:
        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()

        print("=" * 50)
        print("ТАБЛИЦА ПОЛЬЗОВАТЕЛЕЙ (user)")
        print("=" * 50)
        cursor.execute("SELECT * FROM user")
        users = cursor.fetchall()
        print(f"{'ID':<5} {'Username':<15} {'Password (MD5)':<35} {'Email':<20}")
        print("-" * 75)
        for user in users:
            print(f"{user[0]:<5} {user[1]:<15} {user[2]:<35} {user[3]:<20}")

        print("\n")
        print("=" * 50)
        print("ТАБЛИЦА ФАЙЛОВ (file)")
        print("=" * 50)
        cursor.execute("SELECT * FROM file")
        files = cursor.fetchall()
        if files:
            print(f"{'ID':<5} {'Owner ID':<10} {'Filename':<30}")
            print("-" * 50)
            for file in files:
                print(f"{file[0]:<5} {file[1]:<10} {file[2]:<30}")
        else:
            print("Файлов пока нет")

        conn.close()

    except sqlite3.Error as e:
        print(f"Ошибка при чтении базы данных: {e}")
        print("Возможно, база данных не существует или повреждена")


if __name__ == "__main__":
    view_database()