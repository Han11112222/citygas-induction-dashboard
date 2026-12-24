import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# ---------------------------------------------------------
# 1. 페이지 설정
# ---------------------------------------------------------
st.set_page_config(
    page_title="인덕션 전환 추세 분석",
    page_icon="🔥",
    layout="wide"
)

# ---------------------------------------------------------
# 2. 데이터 로드 및 유틸리티
# ---------------------------------------------------------
@st.cache_data(ttl=60)
def load_data_final_v31(url):
    try:
        df = pd.read_excel(url, engine='openpyxl')
    except Exception as e:
        st.error(f"⚠️ 데이터 로드 실패: {e}")
        return pd.DataFrame()

    df.columns = df.columns.astype(str).str.replace(' ', '').str.strip()
    
    target_cols = ['총청구계량기수', '가스레인지연결전수', '사용량(m3)']
    for col in target_cols:
        if col in df.columns:
            df[col] = df[col].astype(str).str.replace(',', '')
            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
    
    if '년월' in df.columns:
        df['년월'] = df['년월'].astype(str).str.strip().str.replace(r'\.0$', '', regex=True)
        df['Date'] = pd.to_datetime(df['년월'], format='%Y%m', errors='coerce')
        df = df.dropna(subset=['Date'])
    
    # 파생 변수
    if '총청구계량기수' in df.columns and '가스레인지연결전수' in df.columns:
        df['인덕션_추정_수'] = df['총청구계량기수'] - df['가스레인지연결전수']
        df['인덕션_전환율'] = df.apply(lambda x: (x['인덕션_추정_수']/x['총청구계량기수']*100) if x['총청구계량기수']>0 else 0, axis=1)
    
    # [연도 정수형 변환]
    df['Year'] = df['Date'].dt.year.astype(int)

    return df

@st.cache_data(ttl=60)
def load_sales_data_final_v31():
    """
    [판매량 데이터 로드]
    단위: 천m³ -> m³ (* 1000)
    """
    url = "https://raw.githubusercontent.com/Han11112222/citygas-induction-dashboard/main/%ED%8C%90%EB%A7%A4%EB%9F%89(%EA%B3%84%ED%9A%8D_%EC%8B%A4%EC%A0%81).xlsx"
    
    try:
        df = pd.read_excel(url, engine='openpyxl', sheet_name='실적_부피')
        df.columns = df.columns.astype(str).str.replace(' ', '').str.strip()
        
        if '연' in df.columns and '월' in df.columns:
             df['Year'] = pd.to_numeric(df['연'], errors='coerce').fillna(0).astype(int)
             df['Date'] = pd.to_datetime(df['Year'].astype(str) + df['월'].astype(str).str.zfill(2) + '01', errors='coerce')
        
        # 합산 대상 컬럼
        household_cols = ['취사용', '개별난방용', '중앙난방용', '자가열전용']
        other_cols = ['일반용', '업무난방용', '냉방용', '산업용', '수송용(CNG)', '수송용(BIO)', '열병합용', '연료전지용', '열전용설비용', '주한미군']
        all_cols = household_cols + other_cols
        
        # 숫자 변환
        for col in all_cols:
            if col in df.columns:
                df[col] = df[col].astype(str).str.replace(',', '')
                df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
            else:
                df[col] = 0
        
        # [단위 보정] 천m³ -> m³ (무조건 * 1000)
        df['가정용_판매량_전체'] = df[household_cols].sum(axis=1) * 1000
        df['기타_판매량_전체'] = df[other_cols].sum(axis=1) * 1000
        df['전체_판매량'] = df['가정용_판매량_전체'] + df['기타_판매량_전체']
        
        return df[['Year', 'Date', '가정용_판매량_전체', '전체_판매량']]
             
    except Exception as e:
        return pd.DataFrame()

@st.cache_data
def convert_df(df):
    return df.to_csv(index=False).encode('utf-8-sig')

# --- [디자인] 컬러 팔레트 (라이트/다크 테마 공용) ---
COLOR_GAS = '#8793a8'          # 가스레인지 : 차분한 회청색 (배경 역할)
COLOR_INDUCTION = '#2a78d6'    # 인덕션(추정) : 강조 파랑
COLOR_LINE = '#eb6834'         # 비율 선 : 주황
COLOR_LOSS_BLUE = '#2a78d6'    # 손실량 (최신 연도)
COLOR_LOSS_PAST = '#8db8ea'    # 손실량 (과거 연도)
COLOR_GRID = 'rgba(128,128,128,0.18)'
COLOR_BAND = 'rgba(42,120,214,0.08)'   # 10% 초과 구간 배경
PRODUCT_COLORS = {'개별난방용': '#2a78d6', '취사난방용': '#eb6834', '취사용': '#1baf7a'}
CHART_CONFIG = {'displaylogo': False, 'modeBarButtonsToRemove': ['lasso2d', 'select2d', 'autoScale2d']}


def style_fig(fig, height=460, title=None):
    """모든 그래프에 공통으로 적용하는 스타일"""
    fig.update_layout(
        height=height,
        margin=dict(l=10, r=30, t=100 if title else 60, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.04, xanchor="right", x=1, title_text=""),
        hovermode="x unified",
        bargap=0.35,
        barcornerradius=4,
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
    )
    if title:
        fig.update_layout(title=dict(text=title, x=0, xanchor="left", y=0.98, yanchor="top", font=dict(size=17)))
    fig.update_xaxes(showgrid=False, zeroline=False, linecolor=COLOR_GRID)
    fig.update_yaxes(gridcolor=COLOR_GRID, zeroline=False, automargin=True, title_standoff=12)
    return fig


def show(fig):
    st.plotly_chart(fig, use_container_width=True, config=CHART_CONFIG)


def add_ratio_line(fig, x, y, name, row=None, label_all=True, digits=1, color=COLOR_LINE):
    """비율 선 + 값 라벨"""
    y = list(y)
    text = [f"{v:.{digits}f}%" for v in y]
    if not label_all:
        text = [''] * (len(text) - 1) + text[-1:]
    trace = go.Scatter(
        x=list(x), y=y, name=name, mode='lines+markers+text', text=text,
        textposition='top center', cliponaxis=False,
        line=dict(color=color, width=2.5),
        marker=dict(size=9, color=color, line=dict(width=2, color='white')),
        hovertemplate=f"%{{y:.{digits}f}}%",
    )
    fig.add_trace(trace, row=row, col=1 if row else None)


def overlay_axes(fig, ratio, left_title, bar_top, ratio_title):
    """막대는 아래쪽, 비율 선은 위쪽에 놓이도록 두 축의 범위를 조정 (겹침 방지)"""
    top = pd.Series(list(ratio), dtype=float).max()
    top = top if pd.notna(top) and top > 0 else 1
    bar_top = bar_top if pd.notna(bar_top) and bar_top > 0 else 1
    fig.update_yaxes(title_text=left_title, range=[0, bar_top * 1.55], secondary_y=False)
    fig.update_yaxes(title_text="", range=[-top * 1.6, top * 1.18], secondary_y=True,
                     showgrid=False, showticklabels=False)


def add_secondary_ratio(fig, x, y, name, digits=1):
    """보조축 비율 선"""
    tmp = go.Figure()
    add_ratio_line(tmp, x, y, name, digits=digits)
    fig.add_trace(tmp.data[0], secondary_y=True)


def composition_fig(x, gas, induction, ratio, height=500, title=None):
    """세대 구성(누적 막대) + 전환율(선)"""
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(go.Bar(x=x, y=gas, name='가스레인지', marker_color=COLOR_GAS,
                         hovertemplate="%{y:,.0f}세대"), secondary_y=False)
    fig.add_trace(go.Bar(x=x, y=induction, name='인덕션(추정)', marker_color=COLOR_INDUCTION,
                         hovertemplate="%{y:,.0f}세대"), secondary_y=False)
    add_secondary_ratio(fig, x, ratio, '전환율')
    style_fig(fig, height=height, title=title)
    fig.update_layout(barmode='stack')
    overlay_axes(fig, ratio, "세대수", (pd.Series(list(gas), dtype=float) + pd.Series(list(induction), dtype=float)).max(), "전환율(%)")
    return fig


def loss_bar(x, y, name, height=460, title=None):
    """손실량 막대 (최신 연도만 진하게 강조)"""
    x, y = list(x), list(y)
    fig = go.Figure(go.Bar(
        x=x, y=y, name=name,
        marker_color=[COLOR_LOSS_PAST] * (len(x) - 1) + [COLOR_LOSS_BLUE] * min(len(x), 1),
        text=[f"{v/10000:,.0f}만" for v in y], textposition='outside', cliponaxis=False,
        hovertemplate="%{y:,.0f} m³",
    ))
    style_fig(fig, height=height, title=title)
    fig.update_layout(showlegend=False)
    fig.update_yaxes(title_text="손실량 (m³)")
    fig.update_xaxes(dtick=1)
    return fig


def sales_vs_loss_fig(data, sales_col, sales_name, share_col):
    """판매량 + 손실 추정량(누적 막대) + 손실 비중(선)"""
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(go.Bar(x=data['Year'], y=data[sales_col], name=sales_name, marker_color=COLOR_GAS,
                         hovertemplate="%{y:,.0f} m³"), secondary_y=False)
    fig.add_trace(go.Bar(x=data['Year'], y=data['연간손실추정_m3'], name='손실 추정량', marker_color=COLOR_LOSS_BLUE,
                         hovertemplate="%{y:,.0f} m³"), secondary_y=False)
    add_secondary_ratio(fig, data['Year'], data[share_col], '손실 비중', digits=2)
    style_fig(fig, height=500)
    fig.update_layout(barmode='stack')
    overlay_axes(fig, data[share_col], "사용량 (m³)", (data[sales_col] + data['연간손실추정_m3']).max(), "손실 비중 (%)")
    fig.update_xaxes(dtick=1)
    return fig

# ---------------------------------------------------------
# 3. 데이터 로드 및 사이드바 구성
# ---------------------------------------------------------
gas_url = "https://raw.githubusercontent.com/Han11112222/citygas-induction-dashboard/main/(ver4)%EA%B0%80%EC%A0%95%EC%9A%A9_%EA%B0%80%EC%8A%A4%EB%A0%88%EC%9D%B8%EC%A7%80_%EC%82%AC%EC%9A%A9%EC%9C%A0%EB%AC%B4(201501_202412).xlsx"

df_raw = load_data_final_v31(gas_url)
df_sales_raw = load_sales_data_final_v31()

if df_raw.empty:
    st.error("🚨 기본 데이터를 불러오지 못했습니다. 잠시 후 다시 시도해주세요.")
    st.stop()

# 대제목
st.title("🔥 인덕션 전환 추세 분석")

# [데이터 로드 확인창]
if not df_sales_raw.empty:
    with st.expander("✅ 판매량 데이터 로드 확인 (단위: m³로 변환됨)"):
        st.write("아래 수치는 **천m³ 단위에 1,000을 곱하여 m³로 변환된** 결과입니다.")
        check_df = df_sales_raw[df_sales_raw['Year'] >= 2024].sort_values('Date', ascending=False).head(5)
        st.dataframe(check_df, use_container_width=True)
else:
    st.warning("⚠️ 판매량 데이터를 불러오는 중입니다.")

with st.sidebar:
    st.header("🔥 분석 메뉴")
    selected_menu = st.radio(
        "분석 메뉴 선택",
        ["원페이지 리뷰 (One Page Review)", "1. 전환 추세 및 상세 분석"]
    )
    
    st.markdown("---")
    st.header("🔍 데이터 필터")
    
    input_monthly_usage = st.number_input(
        "적용할 세대당 월평균 가스 사용량 (m³)", 
        min_value=0.0, 
        max_value=100.0, 
        value=5.0, 
        step=0.5
    )
    st.caption("※ 난방을 제외한 순수 취사 전용 사용량")
    
    st.divider()
    
    min_date, max_date = df_raw['Date'].min(), df_raw['Date'].max()
    start_date, end_date = st.slider("조회 기간", min_date.date(), max_date.date(), (min_date.date(), max_date.date()), format="YYYY.MM")
    
    regions = st.multiselect("지역 선택", sorted(df_raw['시군구'].unique()), default=sorted(df_raw['시군구'].unique()))
    types = st.multiselect("용도 선택", sorted(df_raw['용도'].unique()), default=sorted(df_raw['용도'].unique()))

# 전역 필터 적용
df = df_raw[
    (df_raw['Date'].dt.date >= start_date) & 
    (df_raw['Date'].dt.date <= end_date) & 
    (df_raw['시군구'].isin(regions)) & 
    (df_raw['용도'].isin(types))
]

# ---------------------------------------------------------
# 4. 메인 화면 로직
# ---------------------------------------------------------

st.markdown(f"### 📊 {selected_menu}")

# =========================================================
# [MENU 0] 원페이지 리뷰 (One Page Review)
# =========================================================
if selected_menu == "원페이지 리뷰 (One Page Review)":
    
    # 1. 데이터 준비
    df_dec = df[df['Date'].dt.month == 12].copy()
    
    # 연도별 집계
    df_summary = df_dec.groupby('Year')[['총청구계량기수', '가스레인지연결전수', '인덕션_추정_수']].sum().reset_index()
    df_summary['전환율'] = (df_summary['인덕션_추정_수'] / df_summary['총청구계량기수']) * 100
    df_summary['연간손실_m3'] = df_summary['인덕션_추정_수'] * input_monthly_usage * 12
    
    # 최신 연도, 전년도, 시작 연도
    latest_year = df_summary['Year'].max()
    prev_year = latest_year - 1
    start_year = df_summary['Year'].min()
    
    if not df_summary.empty:
        curr_data = df_summary[df_summary['Year'] == latest_year].iloc[0]
        prev_data = df_summary[df_summary['Year'] == prev_year].iloc[0] if prev_year in df_summary['Year'].values else None
        start_data = df_summary[df_summary['Year'] == start_year].iloc[0] if start_year in df_summary['Year'].values else None
        
        # [수정] 매출액 계산용 단가 1,000원으로 통일
        unit_price_kpi = 1000
        
        # --- 인사이트 데이터 계산 ---
        # 1. 최신 전환율
        latest_rate_val = curr_data['전환율']
        
        # 2. 연평균 상승폭
        if start_data is not None:
            period_years = latest_year - start_year
            rate_diff = latest_rate_val - start_data['전환율']
            avg_growth = rate_diff / period_years if period_years > 0 else 0
            insight_2_growth = f"연평균 +{avg_growth:.2f}%p"
            insight_2_range = f"({start_year}년 {start_data['전환율']:.1f}% → {latest_year}년 {latest_rate_val:.1f}%)"
        else:
            insight_2_growth = "N/A"
            insight_2_range = ""

        # 3. 10% 초과 시점
        over_10_df = df_summary[df_summary['전환율'] > 10.0].sort_values('Year')
        if not over_10_df.empty:
            first_over_year = int(over_10_df.iloc[0]['Year'])
            insight_3 = f"{first_over_year}년 이후 10% 초과"
        else:
            insight_3 = "아직 10% 미만"

        # 4. 손실량
        loss_vol_val = curr_data['연간손실_m3']
        loss_money_val = (loss_vol_val * unit_price_kpi) / 100000000 
        
        # --- KPI 메트릭 (상단) ---
        kpi1, kpi2, kpi3 = st.columns(3)
        with kpi1:
            delta_val = (curr_data['전환율'] - prev_data['전환율']) if prev_data is not None else 0
            st.metric(label=f"🔥 {latest_year}년 인덕션 전환율", value=f"{curr_data['전환율']:.1f}%", delta=f"{delta_val:+.1f}%p (전년 대비)", delta_color="inverse")
        with kpi2:
            delta_loss = curr_data['연간손실_m3'] - (prev_data['연간손실_m3'] if prev_data is not None else 0)
            st.metric(label=f"📉 연간 추정 손실량 (m³)", value=f"{loss_vol_val:,.0f} m³", delta=f"{delta_loss:,.0f} m³ (전년 대비)", delta_color="inverse")
        with kpi3:
            loss_rev = loss_vol_val * unit_price_kpi
            delta_rev = loss_rev - (prev_data['연간손실_m3'] * unit_price_kpi if prev_data is not None else 0)
            st.metric(label=f"💰 추정 손실 매출 (단가 {unit_price_kpi}원)", value=f"{loss_rev/100000000:.2f} 억원", delta=f"{delta_rev/100000000:.2f} 억원 (전년 대비)", delta_color="inverse")

        # --- [형님 요청] 분석 인사이트 (세로 리스트형 - 수정됨) ---
        # st.info 박스 하나에 줄바꿈으로 세로 나열 + 4번 항목 추가
        st.info(f"""
        **💡 분석 인사이트 ({latest_year}년 12월 기준)**
        
        **✔ 현재 전환율 :** {latest_year}년 기준 **{latest_rate_val:.1f}%**
        
        **✔ 상승 추세 :** {insight_2_growth} {insight_2_range}
        
        **✔ 가속화 시점 :** {insight_3} (전환 가속화)
        
        **✔ 전당 사용량 감소 :** 개별난방 전당 사용량이 줄어드는 요인으로 작용
        
        **✔ 손실 규모 :** {loss_vol_val/1000:,.0f}천 m³ **(약 {loss_money_val:.0f}억원)**
        """)
        
        st.markdown("---")

        # 4. 요약 그래프
        col1, col2 = st.columns(2)
        
        # 그래프 1: 전환율 추이
        with col1:
            fig_trend = go.Figure()
            add_ratio_line(fig_trend, df_summary['Year'], df_summary['전환율'], '전환율', color=COLOR_INDUCTION)
            fig_trend.update_traces(fill='tozeroy', fillcolor=COLOR_BAND)
            style_fig(fig_trend, height=420, title="연도별 인덕션 전환율 추이")
            fig_trend.update_layout(showlegend=False)
            fig_trend.update_yaxes(title_text="전환율(%)", range=[0, df_summary['전환율'].max() * 1.2])
            fig_trend.update_xaxes(dtick=1)
            show(fig_trend)

        # 그래프 2: 손실량 추이
        with col2:
            show(loss_bar(df_summary['Year'], df_summary['연간손실_m3'], '손실량', height=420,
                          title="연도별 추정 손실량 추이 (m³)"))

        st.divider()

        # 5. 연도별 요약 데이터 표
        st.markdown("#### 🔢 연도별 요약 데이터 (Data Table)")
        
        df_table = df_summary.copy()
        df_table['연간손실매출(억원)'] = (df_table['연간손실_m3'] * unit_price_kpi / 100000000)
        
        df_table = df_table.rename(columns={
            'Year': '연도',
            '총청구계량기수': '총 계량기 수',
            '인덕션_추정_수': '인덕션 추정 수',
            '전환율': '전환율(%)',
            '연간손실_m3': '연간 손실량(m³)'
        })
        
        cols_to_show = ['연도', '총 계량기 수', '인덕션 추정 수', '전환율(%)', '연간 손실량(m³)', '연간손실매출(억원)']
        df_table = df_table[cols_to_show]
        
        st.dataframe(
            df_table.style
            .format({
                '연도': '{}년',
                '총 계량기 수': '{:,.0f}',
                '인덕션 추정 수': '{:,.0f}',
                '전환율(%)': '{:.1f}%',
                '연간 손실량(m³)': '{:,.0f}',
                '연간손실매출(억원)': '{:.2f}'
            })
            .set_properties(
                subset=['전환율(%)', '연간 손실량(m³)'], 
                **{'background-color': '#e6f0fb', 'font-weight': 'bold', 'color': 'black'}
            ),
            use_container_width=True,
            hide_index=True
        )

    else:
        st.info("선택한 기간에 대한 데이터가 없습니다.")


# =========================================================
# [MENU 1] 전환 추세 및 상세 분석 (기존 탭)
# =========================================================
elif selected_menu == "1. 전환 추세 및 상세 분석":
    
    st.info("""
    **[인덕션 사용가구 추정 방법]**
    1. **인덕션 사용가구 추정** : 총 청구 계량기 수 (12월 기준) - 가스레인지 연결 전수 (12월 기준)
    2. **연간 손실 추정량** : 인덕션 사용가구 추정 × 세대당 월평균 가스 사용량 × 12개월
    """)

    # 1. 월별 트렌드
    st.subheader("1️⃣ 월별 트렌드 (Time Series)")
    df_m = df.groupby('Date')[['총청구계량기수', '가스레인지연결전수', '인덕션_추정_수']].sum().reset_index()
    df_m['전환율'] = (df_m['인덕션_추정_수'] / df_m['총청구계량기수']) * 100
    
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(go.Scatter(x=df_m['Date'], y=df_m['가스레인지연결전수'], name='가스레인지', stackgroup='one',
                             mode='lines', line=dict(width=0, color=COLOR_GAS), fillcolor='rgba(135,147,168,0.65)',
                             hovertemplate="%{y:,.0f}세대"), secondary_y=False)
    fig.add_trace(go.Scatter(x=df_m['Date'], y=df_m['인덕션_추정_수'], name='인덕션(추정)', stackgroup='one',
                             mode='lines', line=dict(width=0, color=COLOR_INDUCTION), fillcolor='rgba(42,120,214,0.85)',
                             hovertemplate="%{y:,.0f}세대"), secondary_y=False)
    fig.add_trace(go.Scatter(x=df_m['Date'], y=df_m['전환율'], name='전환율(%)', mode='lines',
                             line=dict(color=COLOR_LINE, width=3), hovertemplate="%{y:.1f}%"), secondary_y=True)
    style_fig(fig, height=600)
    fig.update_yaxes(title_text="세대수", range=[0, df_m['총청구계량기수'].max() * 1.55], secondary_y=False)
    fig.update_yaxes(title_text="전환율(%)", range=[-df_m['전환율'].max() * 1.6, df_m['전환율'].max() * 1.18],
                     showgrid=False, tickvals=list(range(0, int(df_m['전환율'].max()) + 6, 5)), secondary_y=True)
    fig.update_xaxes(hoverformat="%Y년 %m월")
    show(fig)

    df_m_filtered = df_m[df_m['Date'].dt.year >= 2017].copy()
    st.dataframe(df_m_filtered.style.format({'전환율': '{:.1f}%','총청구계량기수': '{:,.0f}','가스레인지연결전수': '{:,.0f}','인덕션_추정_수': '{:,.0f}'}), use_container_width=True, hide_index=True)
    st.download_button("📥 월별 데이터 다운로드", convert_df(df_m), "monthly_data.csv", "text/csv")

    st.divider()

    # [2] 연도별 분석
    st.subheader("2️⃣ 연도별 수량 및 손실 추정량 분석")
    
    # --- 데이터 처리 ---
    df_dec = df[df['Date'].dt.month == 12].copy()
    df_year_stock = df_dec.groupby('Year')[['총청구계량기수', '가스레인지연결전수', '인덕션_추정_수']].sum().reset_index()
    df_year_stock['Year'] = df_year_stock['Year'].astype(int)
    df_year_stock['전환율'] = (df_year_stock['인덕션_추정_수'] / df_year_stock['총청구계량기수']) * 100
    
    # 연간 총 손실량 계산
    df_year_stock['연간손실추정_m3'] = df_year_stock['인덕션_추정_수'] * input_monthly_usage * 12
    
    if not df_sales_raw.empty:
        df_sales_raw['Year'] = df_sales_raw['Year'].astype(int)
        df_sales_year = df_sales_raw.groupby('Year')[['가정용_판매량_전체', '전체_판매량']].sum().reset_index()
    else:
        df_sales_year = pd.DataFrame(columns=['Year', '가정용_판매량_전체', '전체_판매량'])

    df_year = pd.merge(df_year_stock, df_sales_year, on='Year', how='left')
    if not df_sales_year.empty:
        df_year['가정용_판매량_전체'] = df_year['가정용_판매량_전체'].fillna(0)
        df_year['전체_판매량'] = df_year['전체_판매량'].fillna(0)
    else:
        df_year['가정용_판매량_전체'] = 0
        df_year['전체_판매량'] = 0
        
    df_year['잠재_가정용'] = df_year['가정용_판매량_전체'] + df_year['연간손실추정_m3']
    df_year['손실점유율_가정'] = df_year.apply(lambda x: (x['연간손실추정_m3'] / x['잠재_가정용'] * 100) if x['잠재_가정용'] > 0 else 0, axis=1)
    df_year['잠재_전체'] = df_year['전체_판매량'] + df_year['연간손실추정_m3']
    df_year['손실점유율_전체'] = df_year.apply(lambda x: (x['연간손실추정_m3'] / x['잠재_전체'] * 100) if x['잠재_전체'] > 0 else 0, axis=1)

    df_year_filtered = df_year[df_year['Year'] >= 2017].copy()
    
    highlight_condition = df_year_filtered['전환율'] > 10.0
    start_highlight_year = df_year_filtered.loc[highlight_condition, 'Year'].min() if highlight_condition.any() else None
    end_highlight_year = df_year_filtered['Year'].max()

    # --- 그래프 그리기 ---
    st.markdown("##### 1. 연도별 세대 구성(12월) 및 전환율")
    fig_q = composition_fig(df_year['Year'], df_year['가스레인지연결전수'], df_year['인덕션_추정_수'],
                            df_year['전환율'], height=520)
    if pd.notna(start_highlight_year):
        fig_q.add_vrect(x0=start_highlight_year - 0.5, x1=end_highlight_year + 0.5, fillcolor=COLOR_BAND,
                        layer="below", line_width=0)
        fig_q.add_vline(x=start_highlight_year - 0.5, line_width=1.5, line_dash="dash", line_color=COLOR_INDUCTION)
    fig_q.update_xaxes(dtick=1)
    show(fig_q)

    st.markdown("---") 

    st.markdown("##### 2. 연간 가정용 손실량 추정 및 비중")
    latest_year_val = df_year_filtered['Year'].max()
    latest_loss_val = df_year_filtered[df_year_filtered['Year'] == latest_year_val]['연간손실추정_m3'].values[0] if pd.notna(latest_year_val) else 0

    fig_loss = make_subplots(specs=[[{"secondary_y": True}]])
    fig_loss.add_trace(loss_bar(df_year_filtered['Year'], df_year_filtered['연간손실추정_m3'], '연간 손실량(m³)').data[0], secondary_y=False)
    add_secondary_ratio(fig_loss, df_year_filtered['Year'], df_year_filtered['손실점유율_가정'], '손실 비중(%, 가정용 대비)')
    style_fig(fig_loss, height=500)
    overlay_axes(fig_loss, df_year_filtered['손실점유율_가정'], "연간 손실량 (m³)",
                 df_year_filtered['연간손실추정_m3'].max(), "손실 비중 (%)")
    fig_loss.update_xaxes(dtick=1)
    show(fig_loss)

    # [계산기] - [수정] 기본값 1000으로 변경
    with st.expander("💰 손실 매출 시뮬레이터 (계산기)", expanded=True):
        if pd.notna(latest_year_val):
            c_calc1, c_calc2 = st.columns([1, 2])
            with c_calc1:
                input_price = st.number_input("소매단가(원/m³)", value=1000, step=10) # [수정] 기본값 950 -> 1000
            with c_calc2:
                loss_revenue = latest_loss_val * input_price
                st.metric(
                    label=f"{latest_year_val}년 추정 손실 매출액", 
                    value=f"{loss_revenue/100000000:.2f} 억원",
                    delta=f"손실량: {latest_loss_val:,.0f} m³"
                )
        else:
            st.write("데이터가 없습니다.")

    st.divider()

    # ----------------------------------------------------
    # [하단 그래프] 판매량 비교 (유지)
    # ----------------------------------------------------
    col1, col2 = st.columns(2)
    
    # (좌) 가정용 판매량 vs 손실량
    with col1:
        st.markdown("##### ① 가정용 판매량 vs 손실 추정량")
        show(sales_vs_loss_fig(df_year_filtered, '가정용_판매량_전체', '가정용 판매량', '손실점유율_가정'))

    # (우) 전체 판매량 vs 손실량
    with col2:
        st.markdown("##### ② 전체 판매량 vs 손실 추정량")
        show(sales_vs_loss_fig(df_year_filtered, '전체_판매량', '전체 판매량', '손실점유율_전체'))
    
    # [표 하이라이트]
    st.dataframe(
        df_year_filtered.style
        .format({
            '전환율': '{:.1f}%', '손실점유율_가정': '{:.2f}%', '손실점유율_전체': '{:.2f}%',
            '총청구계량기수': '{:,.0f}', '가스레인지연결전수': '{:,.0f}', '인덕션_추정_수': '{:,.0f}',
            '가정용_판매량_전체': '{:,.0f}', '전체_판매량': '{:,.0f}', '연간손실추정_m3': '{:,.0f}',
            '잠재_가정용': '{:,.0f}', '잠재_전체': '{:,.0f}'
        })
        .set_properties(
            subset=['인덕션_추정_수', '전환율'], 
            **{'background-color': '#e6f0fb', 'font-weight': 'bold', 'color': 'black'}
        ),
        use_container_width=True, hide_index=True
    )
    st.download_button("📥 상세 데이터 다운로드", convert_df(df_year_filtered), "detailed_data.csv", "text/csv")

    st.divider()

    # [3] Drill-down Step 1: 연도 선택 -> 구군별 비교 (12월 기준)
    st.subheader("3️⃣ 상세 분석: 연도 선택 ➡️ 구군별 비교")
    sel_year = st.selectbox("📅 분석할 연도를 선택하세요:", sorted(df['Year'].unique(), reverse=True))
    
    df_gu_stock = df[(df['Year'] == sel_year) & (df['Date'].dt.month == 12)].groupby('시군구')[['총청구계량기수', '가스레인지연결전수', '인덕션_추정_수']].sum().reset_index()
    if df_gu_stock.empty:
         last_month = df[df['Year'] == sel_year]['Date'].max().month
         df_gu_stock = df[(df['Year'] == sel_year) & (df['Date'].dt.month == last_month)].groupby('시군구')[['총청구계량기수', '가스레인지연결전수', '인덕션_추정_수']].sum().reset_index()

    df_gu_stock['전환율'] = (df_gu_stock['인덕션_추정_수'] / df_gu_stock['총청구계량기수']) * 100
    
    c3, c4 = st.columns(2)
    with c3:
        fig_gu1 = composition_fig(df_gu_stock['시군구'], df_gu_stock['가스레인지연결전수'], df_gu_stock['인덕션_추정_수'],
                                  df_gu_stock['전환율'], height=580, title=f"[{sel_year}년] 구군별 세대 구성 (12월 기준)")
        show(fig_gu1)

    with c4:
        df_gu_sort = df_gu_stock.sort_values(by='인덕션_추정_수', ascending=False)
        fig_gu2 = go.Figure(go.Bar(
            x=df_gu_sort['시군구'], y=df_gu_sort['인덕션_추정_수'], marker_color=COLOR_INDUCTION,
            text=[f"{v/1000:,.1f}천" for v in df_gu_sort['인덕션_추정_수']], textposition='outside', cliponaxis=False,
            hovertemplate="%{x}: %{y:,.0f}세대<extra></extra>",
        ))
        style_fig(fig_gu2, height=580, title=f"[{sel_year}년] 구군별 인덕션 도입 수량 순위 (12월 기준)")
        fig_gu2.update_layout(hovermode='closest')
        show(fig_gu2)

    st.dataframe(df_gu_stock.style.format({'전환율': '{:.1f}%', '총청구계량기수': '{:,.0f}', '가스레인지연결전수': '{:,.0f}', '인덕션_추정_수': '{:,.0f}'}), use_container_width=True, hide_index=True)
    st.download_button(f"📥 {sel_year}_구군별_다운로드", convert_df(df_gu_stock), f"{sel_year}_구군별.csv", "text/csv")

    st.divider()

    # [4] 상세분석: 지역별 흐름 (12월 기준 Stock + 연간 Flow)
    st.subheader("4️⃣ 상세 분석: 지역(구군) 선택 ➡️ 연도별 흐름")
    sel_region = st.selectbox("🏙️ 지역(구군)을 선택하세요:", sorted(df['시군구'].unique()))
    
    df_r_stock = df[(df['시군구'] == sel_region) & (df['Date'].dt.month == 12)].copy()
    df_r = df_r_stock.groupby('Year')[['총청구계량기수', '가스레인지연결전수', '인덕션_추정_수']].sum().reset_index()
    df_r['전환율'] = (df_r['인덕션_추정_수'] / df_r['총청구계량기수']) * 100
    df_r['연간손실추정_m3'] = df_r['인덕션_추정_수'] * input_monthly_usage * 12
    
    df_r_filtered = df_r[df_r['Year'] >= 2017].copy()

    c5, c6 = st.columns(2)
    with c5:
        fig_r1 = composition_fig(df_r['Year'], df_r['가스레인지연결전수'], df_r['인덕션_추정_수'], df_r['전환율'],
                                 height=580, title=f"[{sel_region}] 연도별 세대 구성 (12월 기준)")
        fig_r1.update_xaxes(dtick=1)
        show(fig_r1)
    with c6:
        show(loss_bar(df_r_filtered['Year'], df_r_filtered['연간손실추정_m3'], f'[{sel_region}] 추정 손실량',
                      height=580, title=f"[{sel_region}] 연도별 추정 손실량 추이 (m³)"))
    st.dataframe(df_r_filtered.style.format({'전환율': '{:.1f}%', '총청구계량기수': '{:,.0f}', '가스레인지연결전수': '{:,.0f}', '인덕션_추정_수': '{:,.0f}', '연간손실추정_m3': '{:,.0f}'}), use_container_width=True, hide_index=True)
    st.download_button(f"📥 {sel_region}_데이터 다운로드", convert_df(df_r), f"{sel_region}_데이터.csv", "text/csv")

    st.divider()

    # [5] 추가 분석
    st.subheader("5️⃣ 추가 분석")

    # (1) 상품별 미연결 비율
    if '상품명' in df_dec.columns and not df_dec.empty:
        st.markdown("##### ① 상품별 전환율 : 어느 상품에서 빠지는가 (12월 기준)")
        df_prod = df_dec.groupby(['상품명', 'Year'])[['총청구계량기수', '인덕션_추정_수']].sum().reset_index()
        df_prod['비율'] = df_prod['인덕션_추정_수'] / df_prod['총청구계량기수'] * 100
        fig_p = go.Figure()
        for product, color in PRODUCT_COLORS.items():
            d = df_prod[df_prod['상품명'] == product]
            if not d.empty:
                add_ratio_line(fig_p, d['Year'], d['비율'], product, label_all=(product == '개별난방용'), color=color)
        style_fig(fig_p, height=420)
        fig_p.update_yaxes(title_text="전환율(%)", rangemode='tozero')
        fig_p.update_xaxes(dtick=1)
        show(fig_p)

    # (2) 구군 x 연도 히트맵
    if not df_dec.empty:
        st.markdown("##### ② 구군별 전환율 흐름 : 어느 지역이 빠르게 오르는가")
        df_h = df_dec.groupby(['시군구', 'Year'])[['총청구계량기수', '인덕션_추정_수']].sum().reset_index()
        df_h['비율'] = df_h['인덕션_추정_수'] / df_h['총청구계량기수'] * 100
        heat = df_h.pivot(index='시군구', columns='Year', values='비율')
        heat = heat.sort_values(heat.columns.max(), ascending=True)
        fig_h = go.Figure(go.Heatmap(
            z=heat.values, x=[str(c) for c in heat.columns], y=heat.index,
            colorscale=[[0, '#eef4fc'], [0.5, '#6fa6e5'], [1, '#104281']],
            text=heat.values, texttemplate="%{text:.1f}", xgap=2, ygap=2,
            colorbar=dict(title="%"),
            hovertemplate="%{y} %{x}년: %{z:.1f}%<extra></extra>",
        ))
        style_fig(fig_h, height=460)
        fig_h.update_xaxes(type='category')
        fig_h.update_layout(hovermode='closest')
        fig_h.update_yaxes(showgrid=False)
        show(fig_h)

    # (3) 시나리오 전망 : 신규 입주 + 기존 세대 교체
    st.markdown("##### ③ 2030년 전망 : 신규 입주와 기존 세대 교체를 나눠 추정")
    stock = df_year_stock.sort_values('Year')
    if len(stock) >= 3:
        last = stock.iloc[-1]
        last_year = int(last['Year'])
        base = stock.iloc[-3]
        # 기본값: 최근 2년간 가스레인지 연결 전수의 연평균 감소분
        drop = (base['가스레인지연결전수'] - last['가스레인지연결전수']) / (last_year - int(base['Year']))
        drop = int(round(max(drop, 0), -3))

        c1, c2, c3 = st.columns(3)
        new_units = c1.number_input("연간 신규 입주 세대", min_value=0, value=10000, step=1000)
        new_share = c2.slider("신규 입주 세대의 인덕션 비율(%)", 0, 100, 80, step=5)
        replace_units = c3.number_input("기존 세대의 연간 인덕션 교체 수", min_value=0, value=drop, step=1000)

        years = list(range(last_year, max(2030, last_year + 1) + 1))

        def scenario(replace):
            rates, inds = [], []
            for yr in years:
                n = yr - last_year
                meters = last['총청구계량기수'] + new_units * n
                ind = min(last['인덕션_추정_수'] + (new_units * new_share / 100 + replace) * n, meters)
                inds.append(ind)
                rates.append(ind / meters * 100 if meters > 0 else 0)
            return rates, inds

        cases = [('교체 절반', replace_units * 0.5, '#1baf7a'), ('기준', replace_units, COLOR_LINE),
                 ('교체 1.5배', replace_units * 1.5, '#8793a8')]
        results = {name: scenario(r) for name, r, _ in cases}
        rates, inds = results['기준']

        m1, m2, m3 = st.columns(3)
        m1.metric(f"{years[-1]}년 전환율 (기준)", f"{rates[-1]:.1f}%")
        m2.metric(f"{years[-1]}년 전환율 범위", f"{results['교체 절반'][0][-1]:.1f} ~ {results['교체 1.5배'][0][-1]:.1f}%")
        m3.metric(f"{years[-1]}년 연간 손실량 (기준)", f"{inds[-1] * input_monthly_usage * 12:,.0f} m³")

        fig_f = go.Figure()
        add_ratio_line(fig_f, stock['Year'], stock['전환율'], '실적', color=COLOR_INDUCTION)
        for name, _, color in cases:
            add_ratio_line(fig_f, years, results[name][0], name, color=color)
            tr = fig_f.data[-1]
            tr.line.dash = 'dash' if name == '기준' else 'dot'
            tr.text = [''] * (len(years) - 1) + [tr.text[-1]]
        style_fig(fig_f, height=440)
        fig_f.update_yaxes(title_text="전환율(%)", rangemode='tozero')
        fig_f.update_xaxes(dtick=1)
        show(fig_f)
        st.caption(f"※ {last_year}년 12월 실적에 '신규 입주 × 인덕션 비율 + 기존 세대 교체'를 매년 더한 가정치입니다. "
                   f"교체 기본값은 최근 2년 가스레인지 연결 전수의 연평균 감소분이며, 신규 입주 수와 인덕션 비율은 직접 바꿔 보세요.")
    else:
        st.info("전망에는 3개 연도 이상의 12월 데이터가 필요합니다.")
