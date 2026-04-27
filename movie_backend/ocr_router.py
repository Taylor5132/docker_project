import cv2
import numpy as np
import pytesseract
from fastapi import APIRouter, File, UploadFile, HTTPException
from rapidfuzz import process, utils, fuzz
import pymysql

# 라우터 설정 (Prefix를 /api로 설정)
router = APIRouter(
    prefix="/api",
    tags=["Poster OCR"]
)

# DB 접속 정보 (봉수님 환경에 맞춰 수정)
DB_CONFIG = {
    'host': '192.168.0.2',
    'user': 'myself',
    'password': 'pass123#',
    'database': 'movie_db',
    'charset': 'utf8mb4'
}

def get_movie_db_list():
    """DB에서 영화 제목과 코드를 가져오는 함수"""
    conn = pymysql.connect(**DB_CONFIG)
    try:
        with conn.cursor() as cur:
            # 영화 상세 정보 테이블에서 제목과 코드를 조회
            cur.execute("SELECT kobis_movie_cd, movie_nm FROM kobis_movie_detail")
            return cur.fetchall() # [(코드, 제목), ...]
    finally:
        conn.close()

@router.post("/scan-poster")
async def scan_poster(file: UploadFile = File(...)):
    """
    지능형 포스터 스캔 API: 
    1. 위치와 상관없이 이미지 전체를 스캔합니다.
    2. 다중 전처리로 인식률을 극대화합니다.
    3. 부분 일치 검색(Partial Ratio)으로 제목을 정확히 뽑아냅니다.
    """
    # 1. 파일 읽기
    contents = await file.read()
    nparr = np.frombuffer(contents, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    
    if img is None:
        raise HTTPException(status_code=400, detail="유효한 이미지 파일이 아닙니다.")

    # 2. 지능형 멀티 스캔을 위한 이미지 전처리
    # 
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    
    # 버전 A: 대비 강화 버전 (어두운 배경의 글자용)
    enhanced = cv2.equalizeHist(gray)
    
    # 버전 B: 적응형 이진화 버전 (복잡한 배경의 글자용)
    thresh = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
                                   cv2.THRESH_BINARY_INV, 11, 2)

    # 3. 전체 영역 텍스트 추출 (PSM 11: 흩어진 텍스트 찾기 최적화)
    # 한글과 영어를 동시에 인식합니다.
    text_ver1 = pytesseract.image_to_string(enhanced, lang='kor+eng', config='--psm 11')
    text_ver2 = pytesseract.image_to_string(thresh, lang='kor+eng', config='--psm 11')
    
    # 모든 인식 결과를 하나로 합쳐서 검색 대상 '데이터 뭉치'를 만듭니다.
    combined_text = (text_ver1 + " " + text_ver2).replace('\n', ' ').strip()
    
    if not combined_text:
        return {"success": False, "message": "텍스트를 인식하지 못했습니다."}

    # 4. DB 제목 리스트와 지능형 매칭
    movie_data = get_movie_db_list()
    titles = [m[1] for m in movie_data]
    
    # [핵심] scorer=fuzz.partial_ratio
    # "영화 아바타 IMAX 상영" 이라는 문장에서 "아바타"만 있어도 높은 점수를 줍니다.
    match_result = process.extractOne(
        combined_text, 
        titles, 
        scorer=fuzz.partial_ratio, 
        processor=utils.default_process
    )
    
    # 유사도가 75점 이상이면 매칭 성공으로 간주 (상황에 따라 조절 가능)
    if match_result and match_result[1] >= 75:
        matched_title = match_result[0]
        movie_id = [m[0] for m in movie_data if m[1] == matched_title][0]
        
        return {
            "success": True,
            "movie_id": movie_id,
            "title": matched_title,
            "confidence": round(match_result[1], 2),
            "detected_keywords": combined_text[:50] # 디버깅용
        }

    return {
        "success": False, 
        "message": "일치하는 영화를 찾을 수 없습니다.",
        "detected_keywords": combined_text[:50]
    }
