import sys
import urllib.request
import json
import re
import requests
from google import genai
from google.genai import types
import streamlit as st
from newspaper import Article

st.set_page_config(
    page_title="뉴스 요약기",
    page_icon="🗞️",
    layout="wide"
)

NAVER_CLIENT_ID = "VGa9W1vOUaVQHvNMs7VP"
NAVER_CLIENT_SECRET = "LaxdwfphJG"
GEMINI_API_KEY = "AIzaSyD27BAuS7-UfBxcAVtHCU7T-bwv0jd9vKU"

try:
    client = genai.Client(api_key=GEMINI_API_KEY)
except Exception as e:
    st.error(f"Gemini 클라이언트 초기화 오류: {e}")
    sys.exit()

def get_any_news_content(url):
    try:
        article = Article(url, language='ko')
        article.download()
        article.parse()
        if len(article.text) < 50:
            return None
        return article.text
    except Exception:
        return None

def summarize_with_gemini(news_content, title):
    prompt = (
        f"기사 제목: {title}\n"
        "다음 뉴스 기사 원문을 읽고, 독자가 내용을 완벽히 이해할 수 있도록 "
        "핵심 내용을 3~4개의 글머리 기호(bullet point)로 요약해 주세요. "
        "말투는 '집니다/합니다' 체로 정중하게 작성해 주세요.\n\n"
        f"원문:\n{news_content}"
    )
    try:
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompt,
            config=types.GenerateContentConfig(
                safety_settings=[
                    types.SafetySetting(
                        category="HARM_CATEGORY_HATE_SPEECH",
                        threshold="BLOCK_NONE"
                    ),
                    types.SafetySetting(
                        category="HARM_CATEGORY_DANGEROUS_CONTENT",
                        threshold="BLOCK_NONE"
                    ),
                    types.SafetySetting(
                        category="HARM_CATEGORY_HARASSMENT",
                        threshold="BLOCK_NONE"
                    ),
                    types.SafetySetting(
                        category="HARM_CATEGORY_SEXUALLY_EXPLICIT",
                        threshold="BLOCK_NONE"
                    ),
                ]
            )
        )
        return response.text.strip()
    except Exception as e:
        return f"요약 실패 (Error: {e})"

st.title("🗞️ AI 뉴스 요약")
st.markdown("---")

if 'start_index' not in st.session_state:
    st.session_state.start_index = 1
if 'current_query' not in st.session_state:
    st.session_state.current_query = ""

col1, col2 = st.columns([1, 2])

with col1:
    categories = ['경제', '증권', '부동산', 'IT/과학', '사회', '정치', '생활/문화', '세계', '연예', '스포츠']
    selected_category = st.radio("카테고리 선택", categories)

with col2:
    custom_keyword = st.text_input("🔍 관심 키워드 직접 입력 (입력 시 카테고리 무시)", placeholder="예: 비트코인, 인공지능")

final_query = custom_keyword if custom_keyword else selected_category

if final_query != st.session_state.current_query:
    st.session_state.current_query = final_query
    st.session_state.start_index = 1

if st.button("🔄 다른 뉴스 보기 (새로고침)"):
    st.session_state.start_index += 3

if final_query:
    st.subheader(f"📢 '{final_query}' 관련 뉴스 (Page {((st.session_state.start_index - 1) // 3) + 1})")

    progress_text = "뉴스를 찾아 읽고 요약 중입니다..."
    my_bar = st.progress(0, text=progress_text)

    try:
        query = urllib.parse.quote(final_query)
        display = 3
        start = st.session_state.start_index

        url = f"https://openapi.naver.com/v1/search/news.json?query={query}&display={display}&start={start}&sort=date"

        request = urllib.request.Request(url)
        request.add_header("X-Naver-Client-Id", NAVER_CLIENT_ID)
        request.add_header("X-Naver-Client-Secret", NAVER_CLIENT_SECRET)

        response = urllib.request.urlopen(request)
        rescode = response.getcode()

        if rescode == 200:
            response_body = response.read()
            response_dict = json.loads(response_body.decode('utf-8'))
            items = response_dict.get('items', [])

            if items:
                for i, item in enumerate(items):
                    my_bar.progress((i + 1) / len(items), text=f"기사 {i + 1} / {display} 분석 중...")

                    remove_tag = re.compile('<.*?>')
                    title = re.sub(remove_tag, '', item.get('title', ''))
                    link = item.get('link', '')

                    full_content = get_any_news_content(link)

                    if full_content:
                        target_text = full_content
                        domain = link.split('/')[2] if len(link.split('/')) > 2 else "Web"
                        source_type = f"🟢 {domain} 원문 분석"
                    else:
                        target_text = re.sub(remove_tag, '', item.get('description', ''))
                        source_type = "🟡 요약문 분석 (접근 불가)"

                    summary = summarize_with_gemini(target_text, title)

                    with st.container(border=True):
                        st.markdown(f"### {title}")
                        st.caption(f"{source_type} | [원문 링크]({link})")
                        st.markdown(summary)

                my_bar.empty()

            else:
                st.warning("더 이상 표시할 뉴스가 없습니다.")
                if st.button("처음으로 돌아가기"):
                    st.session_state.start_index = 1
                    st.rerun()
        else:
            st.error(f"네이버 API 오류: {rescode}")

    except Exception as e:
        st.error(f"에러 발생: {e}")