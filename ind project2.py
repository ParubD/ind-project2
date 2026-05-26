import streamlit as st
import requests
import pandas as pd
from datetime import datetime, timedelta
import plotly.express as px
import sys

# Налаштування кодування для коректного відображення символів у консолі (UTF-8)
if sys.stdout.encoding.lower() != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

API_KEY = "DEMO_KEY"
BASE_URL = "https://api.nasa.gov/neo/rest/v1/feed"

def fetch_asteroid_data(start_date, end_date):
    """
    Отримує дані з NASA API, враховуючи обмеження в 7 днів на один запит.
    """
    all_asteroids = []
    current_start = start_date
    
    while current_start <= end_date:
        # Один запит може охоплювати максимум 7 днів
        current_end = min(current_start + timedelta(days=7), end_date)
        
        params = {
            "start_date": current_start.strftime("%Y-%m-%d"),
            "end_date": current_end.strftime("%Y-%m-%d"),
            "api_key": API_KEY
        }
        
        response = requests.get(BASE_URL, params=params)
        if response.status_code == 200:
            data = response.json().get("near_earth_objects", {})
            for date_key, asteroids in data.items():
                for ast in asteroids:
                    try:
                        # Отримання розмірів
                        d_min = ast['estimated_diameter']['meters']['estimated_diameter_min']
                        d_max = ast['estimated_diameter']['meters']['estimated_diameter_max']
                        d_avg = (d_min + d_max) / 2
                        
                        # Дані зближення
                        close_appr = ast['close_approach_data'][0]
                        velocity = float(close_appr['relative_velocity']['kilometers_per_hour'])
                        distance = float(close_appr['miss_distance']['kilometers'])
                        
                        all_asteroids.append({
                            "name": ast['name'],
                            "date": close_appr['close_approach_date'],
                            "is_hazardous": ast['is_potentially_hazardous_asteroid'],
                            "diameter_min_m": d_min,
                            "diameter_max_m": d_max,
                            "diameter_avg_m": d_avg,
                            "velocity_kmh": velocity,
                            "miss_distance_km": distance,
                            "orbiting_body": close_appr['orbiting_body']
                        })
                    except (IndexError, KeyError):
                        continue
        else:
            st.error(f"Помилка API: {response.status_code}")
            
        current_start = current_end + timedelta(days=1)
        
    return pd.DataFrame(all_asteroids)

# --- Інтерфейс Streamlit ---
st.set_page_config(page_title="Аналіз Астероїдів NEO", layout="wide")
st.title("Аналіз навколоземних астероїдів (NASA NEO API)")

st.sidebar.header("Налаштування запиту")
mode = st.sidebar.radio(
    "Оберіть період отримання даних:",
    ["Попередні 7 днів", "Наступні 7 днів", "Власний діапазон"]
)

today = datetime.today().date()

if mode == "Попередні 7 днів":
    start_d = today - timedelta(days=7)
    end_d = today
elif mode == "Наступні 7 днів":
    start_d = today
    end_d = today + timedelta(days=7)
else:
    start_d = st.sidebar.date_input("Початкова дата", today - timedelta(days=7))
    end_d = st.sidebar.date_input("Кінцева дата", today)

if st.sidebar.button("Завантажити дані"):
    with st.spinner("Отримання даних від NASA..."):
        df = fetch_asteroid_data(start_d, end_d)
        
        if not df.empty:
            # Збереження у файл CSV у форматі UTF-8
            df.to_csv("asteroids.csv", index=False, encoding="utf-8")
            st.sidebar.success(f"Дані збережено у asteroids.csv! ({len(df)} записів)")
            
            # --- 2. Зведена статистика ---
            st.header("Зведена статистика")
            col1, col2, col3, col4, col5 = st.columns(5)
            
            col1.metric("Загальна кількість", len(df))
            col2.metric("Небезпечних", df['is_hazardous'].sum())
            
            closest = df.loc[df['miss_distance_km'].idxmin()]
            col3.metric("Найближчий", closest['name'], f"{closest['miss_distance_km']:.0f} км")
            
            largest = df.loc[df['diameter_avg_m'].idxmax()]
            col4.metric("Найбільший", largest['name'], f"{largest['diameter_avg_m']:.0f} м")
            
            fastest = df.loc[df['velocity_kmh'].idxmax()]
            col5.metric("Найшвидший", fastest['name'], f"{fastest['velocity_kmh']:.0f} км/год")
            
            st.dataframe(df, use_container_width=True)

            # --- 3. Графічне подання результатів ---
            st.header("Візуалізація даних")
            
            # Графік 1: Кількість астероїдів за днями
            st.subheader("Кількість астероїдів за днями")
            daily_counts = df.groupby('date').size().reset_index(name='count')
            fig1 = px.bar(daily_counts, x='date', y='count', text='count', color='count', 
                          color_continuous_scale='Blues')
            st.plotly_chart(fig1, use_container_width=True)

            col_chart1, col_chart2 = st.columns(2)
            
            # Графік 2: Співвідношення безпечних та небезпечних
            with col_chart1:
                st.subheader("Небезпечні vs Безпечні")
                fig2 = px.pie(df, names='is_hazardous', color='is_hazardous',
                              color_discrete_map={True: 'red', False: 'green'})
                st.plotly_chart(fig2, use_container_width=True)

            # Графік 3: Топ-10 найближчих
            with col_chart2:
                st.subheader("Топ-10 найближчих астероїдів")
                top10_closest = df.nsmallest(10, 'miss_distance_km')
                fig3 = px.bar(top10_closest, x='name', y='miss_distance_km', color='is_hazardous')
                st.plotly_chart(fig3, use_container_width=True)

            col_chart3, col_chart4 = st.columns(2)

            # Графік 4: Залежність розміру від відстані
            with col_chart3:
                st.subheader("Розмір vs Відстань до Землі")
                fig4 = px.scatter(df, x='miss_distance_km', y='diameter_avg_m', 
                                  color='is_hazardous', size='diameter_avg_m',
                                  hover_name='name', log_x=True)
                st.plotly_chart(fig4, use_container_width=True)

            # Графік 5: Залежність швидкості від відстані
            with col_chart4:
                st.subheader("Швидкість vs Відстань до Землі")
                fig5 = px.scatter(df, x='miss_distance_km', y='velocity_kmh', 
                                  color='is_hazardous', hover_name='name')
                st.plotly_chart(fig5, use_container_width=True)

        else:
            st.warning("За обраний період не знайдено даних або сталася помилка.")