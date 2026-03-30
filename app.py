from flask import Flask, request, jsonify
from datetime import datetime, timedelta
import mysql.connector

app = Flask(__name__)

db = mysql.connector.connect(
    host="localhost",
    user="root",
    password="123456789",
    database="LIBRARY"
)

# 🔍 Helper function للبحث عن كتاب
def find_book(question, books):
    question = question.lower().strip()

    for book in books:
        title = book['TITLE'].lower()

        # match كامل
        if title in question:
            return book

        # match بأي كلمة (مع فلترة كلمات صغيرة)
        title_words = [w for w in title.split() if len(w) > 2]
        if any(word in question for word in title_words):
            return book

    return None


@app.route('/ask', methods=['POST'])
def ask():
    data = request.json

    if not data or "question" not in data:
        return jsonify({"answer": "Please provide a question."})

    username = data.get("username", "Guest")
    question = data['question'].lower().strip()

    cursor = db.cursor(dictionary=True)

    # 📚 نجيب الكتب مرة واحدة
    cursor.execute("SELECT * FROM BOOKS")
    books = cursor.fetchall()

    # =========================
    # 1️⃣ Borrow
    # =========================
    if "borrow" in question:
        book = find_book(question, books)

        if not book:
            return jsonify({"answer": "I couldn't find that book."})

        if book['AVAILABLE'] <= 0:
            return jsonify({
                "answer": f"'{book['TITLE']}' is not available ❌"
            })

        borrow_date = datetime.now().date()
        return_date = borrow_date + timedelta(days=14)

        try:
            cursor.execute("""
                INSERT INTO BORROW (BOOK_ID, USER_NAME, BORROW_DATE, RETURN_DATE, STATUS)
                VALUES (%s, %s, %s, %s, %s)
            """, (book['ID'], username, borrow_date, return_date, "borrowed"))

            cursor.execute("""
                UPDATE BOOKS 
                SET AVAILABLE = AVAILABLE - 1 
                WHERE ID = %s
            """, (book['ID'],))

            db.commit()

        except Exception as e:
            db.rollback()
            return jsonify({"answer": "Error while borrowing book."})

        return jsonify({
            "answer": f"You borrowed '{book['TITLE']}' ✅\nReturn date: {return_date}\nLocation: {book['LOCATION']}"
        })

    # =========================
    # 2️⃣ Due date
    # =========================
    if "due" in question or "return date" in question:
        book = find_book(question, books)

        if not book:
            return jsonify({"answer": "I couldn't find that book."})

        cursor.execute("""
            SELECT * FROM BORROW
            WHERE BOOK_ID = %s AND USER_NAME = %s AND STATUS = 'borrowed'
            ORDER BY BORROW_DATE DESC LIMIT 1
        """, (book['ID'], username))

        borrow_info = cursor.fetchone()

        if borrow_info:
            return jsonify({
                "answer": f"'{book['TITLE']}' is due on {borrow_info['RETURN_DATE']}"
            })
        else:
            return jsonify({
                "answer": f"You didn't borrow '{book['TITLE']}'"
            })

    # =========================
    # 3️⃣ Availability
    # =========================
    if "available" in question:
        book = find_book(question, books)

        if not book:
            return jsonify({"answer": "I couldn't find that book."})

        if book['AVAILABLE'] > 0:
            return jsonify({
                "answer": f"Yes, '{book['TITLE']}' is available ✅\nLocation: {book['LOCATION']}"
            })
        else:
            return jsonify({
                "answer": f"'{book['TITLE']}' is not available ❌"
            })

    # =========================
    # 4️⃣ All books
    # =========================
    if "all books" in question:
        titles = [f"{book['TITLE']} ({book['LOCATION']})" for book in books]
        return jsonify({
            "answer": f"Books:\n" + "\n".join(titles)
        })

    # =========================
    # 5️⃣ Field search
    # =========================
    cursor.execute("SELECT DISTINCT FIELD FROM BOOKS")
    fields = [f['FIELD'].lower().strip() for f in cursor.fetchall()]

    for f in fields:
        if f in question:
            cursor.execute("""
                SELECT * FROM BOOKS 
                WHERE LOWER(TRIM(FIELD)) = %s
            """, (f,))
            results = cursor.fetchall()

            if not results:
                return jsonify({"answer": f"No books found in {f}."})

            titles = [f"{b['TITLE']} ({b['LOCATION']})" for b in results]

            return jsonify({
                "answer": f"{len(results)} books in {f}:\n" + "\n".join(titles)
            })

    # =========================
    # ❌ Fallback
    # =========================
    return jsonify({
        "answer": "I didn't understand.Try: borrow, available, due, or all books."
    })


app.run(debug=True)