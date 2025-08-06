# config/config.py
import psycopg2
import streamlit as st

def get_connection(user_id=None):
    """
    Retorna una conexión a la base de datos según la opción elegida por el usuario
    y guardada en st.session_state['db_elegida'].
    """
    try:
        # Por defecto si no se ha seleccionado, usa local
        db_source = st.session_state.get('db_elegida', 'local')
        db_source = str(db_source).strip().lower()
        # Para depuración, puedes descomentar la siguiente línea:
        # st.write(f"Conexión seleccionada: {db_source}")

        if db_source == 'remota':
            # 🔐 Conexión remota a Render (prueba con sslmode='disable')
            try:
                conn = psycopg2.connect(
                    dbname="boutique_a8i5j",
                    user="boutique_a8i5j_user",
                    password="Mp2ek7h7NKehTUt8hdnzD08SyNf4e0eo",
                    host="dpg-d28o6k6uubusr73doghq-a.oregon-postgres.render.com",
                    port="5432",
                    sslmode="disable",
                    client_encoding="UTF8",
                    options="-c search_path=boutique,public"
                )
            except Exception as err:
                raise RuntimeError(f"Error de conexión a la base de datos (remota): {err}")
        else:
            # 🖥️ Conexión local
            conn = psycopg2.connect(
                dbname="boutique",
                user="postgres",
                password="123456",
                host="localhost",
                port="5432",
                client_encoding="UTF8",
                options="-c search_path=boutique,public"
            )

        if user_id:
            with conn.cursor() as cur:
                cur.execute(f"SET app.current_user_id = {user_id}")

        return conn

    except psycopg2.Error as e:
        raise RuntimeError(f"Error de conexión a la base de datos ({db_source}): {e}")
# config/config.py
import psycopg2
import streamlit as st

def get_connection(user_id=None):
    """
    Retorna una conexión a la base de datos según la opción elegida por el usuario
    y guardada en st.session_state['db_elegida'].
    """
    try:
        # Por defecto si no se ha seleccionado, usa local
        db_source = st.session_state.get('db_elegida', 'local')

        if db_source == 'remota':
            # 🔐 Conexión remota a Render
            conn = psycopg2.connect(
                dbname="boutique_a8i5j",
                user="boutique_a8i5j_user",
                password="Mp2ek7h7NKehTUt8hdnzD08SyNf4e0eo",
                host="dpg-d28o6k6uubusr73doghq-a.oregon-postgres.render.com",
                port="5432",
                sslmode="require",
                client_encoding="UTF8",
                options="-c search_path=boutique,public"
            )
        else:
            # 🖥️ Conexión local
            conn = psycopg2.connect(
                dbname="boutique",
                user="postgres",
                password="123456",
                host="localhost",
                port="5432",
                client_encoding="UTF8",
                options="-c search_path=boutique,public"
            )

        if user_id:
            with conn.cursor() as cur:
                cur.execute(f"SET app.current_user_id = {user_id}")

        return conn

    except psycopg2.Error as e:
        raise RuntimeError(f"Error de conexión a la base de datos ({db_source}): {e}")
