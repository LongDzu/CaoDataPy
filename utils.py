from datetime import datetime, date
import hashlib
import re, random

def parse_date(raw_date):
    try:
        return datetime.strptime(raw_date.strip(), "%d/%m/%Y").date()
    except:
        return date.today()

def extract_duration(duration_str):
    if (re.search("0 phút",duration_str)):
        return random_duration()  # Mặc định nếu không có dữ liệu

        # Tìm số phút đầu tiên trong chuỗi, ví dụ: "109 phút" -> 109
    match = re.search(r'(\d+)\s*(phút|min|minutes)?', duration_str.lower())
    if match:
        return int(match.group(1))
    return random_duration()

def random_duration():
    return random.randint(110, 140)

def safe_text(text, default="", maxlen=None):
    if not text:
        return default
    result = text.strip()
    return result[:maxlen] if maxlen else result

def get_next_movie_id(conn):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT movie_id FROM movietheater_movie
            WHERE movie_id LIKE 'MOV%'
            ORDER BY movie_id DESC LIMIT 1
        """)
        row = cur.fetchone()
        if row:
            last_id = int(row[0][3:])  # Bỏ 'MOV' lấy số
            next_id = last_id + 1
        else:
            next_id = 1
        return f"MOV{next_id:05d}"


def parse_rating(rating_text):
    if not rating_text:
        return 9
    digits = ''.join(filter(str.isdigit, rating_text))
    return int(digits) if digits else 9
