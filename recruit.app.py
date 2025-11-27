import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
import numpy as np

# ページ設定
st.set_page_config(
    page_title="採用管理ダッシュボード",
    page_icon="📊",
    layout="wide"
)

# タイトル
st.title("📊 採用管理ダッシュボード")

# データ読み込み関数
@st.cache_data
def load_data(uploaded_file):
    try:
        # CSVファイルの読み込み（文字化け対策）
        df = pd.read_csv(uploaded_file, encoding='utf-8-sig')
        
        # 日付型への変換
        if '応募日' in df.columns:
            df['応募日'] = pd.to_datetime(df['応募日'], errors='coerce')
        
        # 年齢の算出（生年月日から）
        if '生年月日' in df.columns:
            df['生年月日'] = pd.to_datetime(df['生年月日'], errors='coerce')
            df['年齢'] = ((datetime.now() - df['生年月日']).dt.days / 365.25).astype(int)
        
        # 欠損値の処理
        df['選考ステータス'] = df['選考ステータス'].fillna('不明')
        df['選考ステップ'] = df['選考ステップ'].fillna('不明')
        df['応募経路'] = df['応募経路'].fillna('不明')
        
        return df
    except Exception as e:
        st.error(f"データ読み込みエラー: {str(e)}")
        return None

# ファイルアップローダー
uploaded_file = st.file_uploader("CSVファイルをアップロードしてください", type=['csv'])

if uploaded_file is not None:
    df = load_data(uploaded_file)
    
    if df is not None and len(df) > 0:
        # サイドバー：フィルタ機能
        st.sidebar.header("🔍 フィルタ設定")
        
        # 期間指定
        if '応募日' in df.columns and df['応募日'].notna().any():
            min_date = df['応募日'].min().date()
            max_date = df['応募日'].max().date()
            
            date_range = st.sidebar.date_input(
                "応募日の期間",
                value=(min_date, max_date),
                min_value=min_date,
                max_value=max_date
            )
            
            if len(date_range) == 2:
                df_filtered = df[
                    (df['応募日'].dt.date >= date_range[0]) & 
                    (df['応募日'].dt.date <= date_range[1])
                ]
            else:
                df_filtered = df
        else:
            df_filtered = df
        
        # 求人タイトル（複数選択）
        if '求人タイトル' in df_filtered.columns:
            job_titles = ['全て'] + sorted(df_filtered['求人タイトル'].dropna().unique().tolist())
            selected_jobs = st.sidebar.multiselect(
                "求人タイトル",
                options=job_titles,
                default=['全て']
            )
            
            if '全て' not in selected_jobs and len(selected_jobs) > 0:
                df_filtered = df_filtered[df_filtered['求人タイトル'].isin(selected_jobs)]
        
        # 応募経路
        if '応募経路' in df_filtered.columns:
            channels = ['全て'] + sorted(df_filtered['応募経路'].dropna().unique().tolist())
            selected_channel = st.sidebar.selectbox(
                "応募経路",
                options=channels
            )
            
            if selected_channel != '全て':
                df_filtered = df_filtered[df_filtered['応募経路'] == selected_channel]
        
        st.sidebar.markdown("---")
        st.sidebar.info(f"フィルタ後のデータ件数: {len(df_filtered)} 件")
        
        # メインパネル
        if len(df_filtered) == 0:
            st.warning("フィルタ条件に一致するデータがありません。")
        else:
            # (1) 重要KPI
            st.header("📈 重要KPI")
            
            col1, col2, col3, col4, col5 = st.columns(5)
            
            # 総応募数
            total_applications = len(df_filtered)
            
            # 書類通過率の計算
            if '1次書類選考総合評価グレード' in df_filtered.columns:
                passed_docs = df_filtered['1次書類選考総合評価グレード'].notna().sum()
                doc_pass_rate = (passed_docs / total_applications * 100) if total_applications > 0 else 0
            else:
                passed_docs = 0
                doc_pass_rate = 0
            
            # 1次面接通過率
            if '1次面接総合評価グレード' in df_filtered.columns:
                passed_interview = df_filtered['1次面接総合評価グレード'].notna().sum()
                interview_pass_rate = (passed_interview / passed_docs * 100) if passed_docs > 0 else 0
            else:
                interview_pass_rate = 0
            
            # 進行中候補者数
            if '選考ステータス' in df_filtered.columns:
                in_progress = len(df_filtered[df_filtered['選考ステータス'] == '進行中'])
            else:
                in_progress = 0
            
            # オファー承諾数
            if '選考ステータス' in df_filtered.columns:
                offers = len(df_filtered[df_filtered['選考ステータス'] == 'オファー承諾'])
            else:
                offers = 0
            
            with col1:
                st.metric("総応募数", f"{total_applications:,}")
            with col2:
                st.metric("書類通過率", f"{doc_pass_rate:.1f}%")
            with col3:
                st.metric("1次面接通過率", f"{interview_pass_rate:.1f}%")
            with col4:
                st.metric("進行中", f"{in_progress:,}")
            with col5:
                st.metric("オファー承諾", f"{offers:,}")
            
            st.markdown("---")
            
            # (2) 選考ファネル分析
            st.header("🔻 選考ファネル分析")
            
            # ファネルデータの作成
            funnel_data = {
                '応募': total_applications,
                '書類選考': passed_docs,
                '1次面接': passed_interview,
            }
            
            # 2次面接以降のステップを推定
            if '選考ステップ' in df_filtered.columns:
                second_interview = len(df_filtered[df_filtered['選考ステップ'].str.contains('2次面接|二次面接', na=False, case=False)])
                final_interview = len(df_filtered[df_filtered['選考ステップ'].str.contains('最終面接', na=False, case=False)])
                funnel_data['2次面接'] = second_interview
                funnel_data['最終面接'] = final_interview
            
            funnel_data['オファー'] = offers
            
            # 入社数（オファー承諾と同じと仮定）
            funnel_data['入社'] = offers
            
            # ファネルチャート作成
            fig_funnel = go.Figure(go.Funnel(
                y=list(funnel_data.keys()),
                x=list(funnel_data.values()),
                textposition="inside",
                textinfo="value+percent initial",
                marker=dict(color=["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b", "#e377c2"])
            ))
            
            fig_funnel.update_layout(
                title="選考プロセスファネル",
                height=500
            )
            
            st.plotly_chart(fig_funnel, use_container_width=True)
            
            st.markdown("---")
            
            # (3) 時系列推移
            st.header("📅 時系列推移")
            
            if '応募日' in df_filtered.columns and df_filtered['応募日'].notna().any():
                # 月別集計
                df_filtered['応募月'] = df_filtered['応募日'].dt.to_period('M').astype(str)
                
                monthly_apps = df_filtered.groupby('応募月').size().reset_index(name='応募数')
                
                # オファー承諾数の月別集計
                df_offers = df_filtered[df_filtered['選考ステータス'] == 'オファー承諾']
                if len(df_offers) > 0 and '応募日' in df_offers.columns:
                    df_offers['応募月'] = df_offers['応募日'].dt.to_period('M').astype(str)
                    monthly_offers = df_offers.groupby('応募月').size().reset_index(name='オファー承諾数')
                    monthly_data = pd.merge(monthly_apps, monthly_offers, on='応募月', how='left').fillna(0)
                else:
                    monthly_data = monthly_apps
                    monthly_data['オファー承諾数'] = 0
                
                # 複合グラフ作成
                fig_timeline = go.Figure()
                
                fig_timeline.add_trace(go.Bar(
                    x=monthly_data['応募月'],
                    y=monthly_data['応募数'],
                    name='応募数',
                    marker_color='lightblue'
                ))
                
                fig_timeline.add_trace(go.Scatter(
                    x=monthly_data['応募月'],
                    y=monthly_data['オファー承諾数'],
                    name='オファー承諾数',
                    mode='lines+markers',
                    marker=dict(size=10, color='red'),
                    line=dict(width=3, color='red'),
                    yaxis='y2'
                ))
                
                fig_timeline.update_layout(
                    title="月別応募推移とオファー承諾数",
                    xaxis_title="月",
                    yaxis_title="応募数",
                    yaxis2=dict(
                        title="オファー承諾数",
                        overlaying='y',
                        side='right'
                    ),
                    height=400,
                    hovermode='x unified'
                )
                
                st.plotly_chart(fig_timeline, use_container_width=True)
            else:
                st.warning("応募日データがありません。")
            
            st.markdown("---")
            
            # (4) チャネル別パフォーマンス
            st.header("🎯 チャネル別パフォーマンス")
            
            col1, col2 = st.columns(2)
            
            with col1:
                if '応募経路' in df_filtered.columns:
                    channel_counts = df_filtered['応募経路'].value_counts().reset_index()
                    channel_counts.columns = ['応募経路', '応募数']
                    
                    fig_channel = px.bar(
                        channel_counts,
                        x='応募経路',
                        y='応募数',
                        title="応募経路別の応募数",
                        color='応募数',
                        color_continuous_scale='Blues'
                    )
                    fig_channel.update_layout(height=400)
                    st.plotly_chart(fig_channel, use_container_width=True)
            
            with col2:
                if '応募経路' in df_filtered.columns and '1次書類選考総合評価グレード' in df_filtered.columns:
                    # チャネル別書類通過率
                    channel_performance = df_filtered.groupby('応募経路').agg(
                        応募数=('応募ID', 'count'),
                        書類通過数=('1次書類選考総合評価グレード', lambda x: x.notna().sum())
                    ).reset_index()
                    
                    channel_performance['書類通過率'] = (
                        channel_performance['書類通過数'] / channel_performance['応募数'] * 100
                    )
                    
                    fig_channel_quality = px.bar(
                        channel_performance,
                        x='応募経路',
                        y='書類通過率',
                        title="応募経路別の書類通過率",
                        color='書類通過率',
                        color_continuous_scale='Greens'
                    )
                    fig_channel_quality.update_layout(height=400)
                    st.plotly_chart(fig_channel_quality, use_container_width=True)
            
            st.markdown("---")
            
            # (5) 不採用・辞退理由の分析
            st.header("❌ 不採用・辞退理由の分析")
            
            if 'プロセス終了理由（主な理由）' in df_filtered.columns:
                # 終了理由のある候補者のみ抽出
                df_ended = df_filtered[df_filtered['プロセス終了理由（主な理由）'].notna()]
                
                if len(df_ended) > 0:
                    reason_counts = df_ended['プロセス終了理由（主な理由）'].value_counts().reset_index()
                    reason_counts.columns = ['終了理由', '件数']
                    
                    col1, col2 = st.columns(2)
                    
                    with col1:
                        fig_reason_pie = px.pie(
                            reason_counts.head(10),
                            values='件数',
                            names='終了理由',
                            title="プロセス終了理由の内訳（上位10件）"
                        )
                        fig_reason_pie.update_layout(height=400)
                        st.plotly_chart(fig_reason_pie, use_container_width=True)
                    
                    with col2:
                        fig_reason_bar = px.bar(
                            reason_counts.head(10),
                            x='件数',
                            y='終了理由',
                            orientation='h',
                            title="プロセス終了理由ランキング（上位10件）",
                            color='件数',
                            color_continuous_scale='Reds'
                        )
                        fig_reason_bar.update_layout(height=400, yaxis={'categoryorder': 'total ascending'})
                        st.plotly_chart(fig_reason_bar, use_container_width=True)
                else:
                    st.info("プロセス終了理由のデータがありません。")
            else:
                st.info("プロセス終了理由のカラムがありません。")
            
            # データテーブル表示（オプション）
            with st.expander("📋 フィルタ後のデータを表示"):
                st.dataframe(df_filtered, height=300)
    else:
        st.error("データが空か、正しく読み込めませんでした。")
else:
    st.info("👆 CSVファイルをアップロードしてダッシュボードを表示します。")
    
    # サンプルデータ構造の説明
    st.markdown("""
    ### 📋 必要なCSVカラム
    - `応募ID`: 応募者の一意識別子
    - `求人タイトル`: 求人の名称
    - `応募日`: 応募した日付（例: 2025-09-05 03:12:31）
    - `応募経路`: 応募のチャネル（例: リファラル、求人サイト等）
    - `性別`: 応募者の性別
    - `生年月日`: 年齢算出用
    - `選考ステータス`: 進行中、不採用、辞退、オファー承諾等
    - `選考ステップ`: 現在の選考段階
    - `1次書類選考総合評価グレード`: A、B、C等のグレード
    - `1次面接総合評価グレード`: A、B、C等のグレード
    - `プロセス終了理由（主な理由）`: 不採用・辞退の理由
    """)
