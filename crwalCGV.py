import psycopg2
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from bs4 import BeautifulSoup
import time
from utils import safe_text, extract_duration, parse_date, parse_rating
from dateutil.relativedelta import relativedelta

BASE_URL = "https://www.cgv.vn"

DB_CONFIG = {
    "host": "dpg-d2257n3e5dus7399f8kg-a.oregon-postgres.render.com",
    "port": 5432,
    "dbname": "ojt_group3_z40c",
    "user": "ojt_group3_user",
    "password": "DVXfOf8BHOCKfRhCHyY6OAXivrX7CHa4"
}

def setup_driver():
    options = Options()
    options.add_argument("--headless")
    options.add_argument("--disable-gpu")
    return webdriver.Chrome(options=options)

def get_info_by_label(soup, label_text):
    blocks = soup.select("div.movie-info")
    for block in blocks:
        label = block.select_one("label")
        if label and label_text in label.get_text(strip=True):
            value = block.select_one("div.std")
            return value.get_text(strip=True) if value else ""
    return ""

def get_next_movie_id(conn):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT movie_id FROM movie_backup
            WHERE movie_id LIKE 'MOV%'
            ORDER BY movie_id DESC LIMIT 1
        """)
        row = cur.fetchone()
        if row:
            last_id = int(row[0][3:])
            next_id = last_id + 1
        else:
            next_id = 1
        return f"MOV{next_id:05d}"

def movie_exists(conn, movie_name_vn):
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM movie_backup WHERE movie_name_vn = %s", (movie_name_vn,))
        return cur.fetchone() is not None


def movie_exists_by_name_vn(conn, movie_name_vn):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT 1 FROM movie_backup
            WHERE movie_name_vn = %s
            LIMIT 1
        """, (movie_name_vn,))
        return cur.fetchone() is not None


def insert_movie(conn, data):
    with conn.cursor() as cur:
        sql = """
            INSERT INTO movie_backup (
                movie_name_english, movie_name_vn, director, actor, release_date, end_date,
                duration, movie_production_company, content,
                movie_img_banner, movie_img_poster, link_trailer, language,
                minimumage, is_remove
            ) VALUES (
                %(movie_name_english)s, %(movie_name_vn)s, %(director)s, %(actor)s, %(release_date)s, %(end_date)s,
                %(duration)s, %(movie_production_company)s, %(content)s,
                %(movie_img_banner)s, %(movie_img_poster)s, %(link_trailer)s, %(language)s,
                %(minimumage)s, %(is_remove)s
            )
        """
        cur.execute(sql, data)
    conn.commit()

def get_movie_details(link, driver, conn):
    driver.get(link)
    time.sleep(3)

    soup = BeautifulSoup(driver.page_source, "html.parser")
    title_tag = soup.select_one("div.product-name span.h1")
    if not title_tag:
        print(f"⚠️ Không tìm thấy tiêu đề tại {link}")
        return None

    title = title_tag.get_text(strip=True)

    poster_tag = soup.select_one("div.product-img-box img")
    poster = poster_tag["src"] if poster_tag else ""

    raw_director = get_info_by_label(soup, "Đạo diễn")
    raw_actor = get_info_by_label(soup, "Diễn viên")
    raw_duration = get_info_by_label(soup, "Thời lượng")
    raw_date = get_info_by_label(soup, "Khởi chiếu")
    # raw_rating = get_info_by_label(soup, "Rated")

    from_date = parse_date(raw_date)
    to_date = from_date + relativedelta(months=2) if from_date else None

    trailer_frame = soup.select_one("div.product_view_trailer iframe")
    trailer_id = ""
    if trailer_frame and "src" in trailer_frame.attrs:
        src = trailer_frame["src"]
        trailer_id = src.split("/")[-1].split("?")[0]

    content_tag = soup.select_one("div.tab-content div.std")
    content = content_tag.get_text(strip=True) if content_tag else ""

    return {
        "movie_name_english": "Unknown (update later)",
        "movie_name_vn": safe_text(title),
        "director": safe_text(raw_director, "Không rõ", 255),
        "actor": safe_text(raw_actor, "Đang cập nhật", 255),
        "release_date": from_date.strftime("%Y-%m-%d") if from_date else None,
        "end_date": to_date.strftime("%Y-%m-%d") if to_date else None,
        "duration": extract_duration(raw_duration),
        "movie_production_company": "CGV / Unknown",
        "content": safe_text(content, "Không có mô tả", 1000),
        "movie_img_banner": "https://dummyimage.com/banner.jpg",  # thay bằng ảnh phù hợp nếu có
        "movie_img_poster": poster,
        "link_trailer": "https://www.youtube.com/watch?v="+ trailer_id,
        "language": "Tiếng Việt",  # hoặc parse nếu cần
        "minimumage": 13,  # mặc định nếu không có
        "is_remove": 0
    }


def crawl_and_save():
    driver = setup_driver()
    conn = psycopg2.connect(**DB_CONFIG)

    driver.get("https://www.cgv.vn/default/movies/now-showing.html")
    time.sleep(3)
    soup = BeautifulSoup(driver.page_source, "html.parser")
    movie_links = [a["href"] for a in soup.select("a.product-image") if a.get("href")]

    print(f"🔍 Tìm thấy {len(movie_links)} phim")

    for link in movie_links:
        full_link = link if link.startswith("http") else BASE_URL + link
        print(f"🎬 Crawling {full_link}")
        try:
            data = get_movie_details(full_link, driver, conn)
            if data:
                if(movie_exists_by_name_vn(conn,data["movie_name_vn"])is False):
                    insert_movie(conn, data)
                    print("next")
                # print({data[]})
                print(f"✅ Đã lưu phim: {data['movie_name_vn']}")
            else:
                print(f"⚠️ Bỏ qua phim: {full_link}")
            time.sleep(2)
        except Exception as e:
            print(f"❌ Lỗi phim {full_link}: {e}")

    driver.quit()
    conn.close()
    print("🏁 Đã hoàn thành lưu dữ liệu vào Database")

if __name__ == "__main__":
    crawl_and_save()
