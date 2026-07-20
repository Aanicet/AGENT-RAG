import streamlit as st

from utils.api_client import APIError, current_user, is_authenticated, login, logout, stats_overview

st.set_page_config(page_title="Ceiba RAG Agent", page_icon="🤖", layout="wide")


def render_login() -> None:
    st.title("🤖 Ceiba RAG Agent")
    st.caption("Assistant IA d'entreprise basé sur vos documents")

    _, col, _ = st.columns([1, 1.2, 1])
    with col:
        with st.form("login_form"):
            st.subheader("Connexion")
            email = st.text_input("Email")
            password = st.text_input("Mot de passe", type="password")
            submitted = st.form_submit_button("Se connecter", use_container_width=True)

        if submitted:
            try:
                login(email, password)
                st.rerun()
            except APIError as exc:
                st.error(f"Échec de connexion : {exc.detail}")


def render_dashboard() -> None:
    user = current_user()

    with st.sidebar:
        st.markdown(f"**{user.get('full_name', '')}**")
        st.caption(user.get("email", ""))
        st.caption(f"Rôle : {user.get('role', '')}")
        if st.button("Se déconnecter", use_container_width=True):
            logout()
            st.rerun()

    st.title("🤖 Tableau de bord")
    st.caption(
        "Utilisez le menu latéral pour accéder à **📄 Documents** (upload et gestion) "
        "et **💬 Chat** (poser des questions sur vos documents)."
    )

    if user.get("role") == "admin":
        try:
            stats = stats_overview()
        except APIError as exc:
            st.warning(f"Impossible de charger les statistiques : {exc.detail}")
            return

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Documents", stats["total_documents"])
        c2.metric("Utilisateurs", stats["total_users"])
        c3.metric("Questions posées", stats["total_questions"])
        avg_ms = stats.get("average_response_time_ms")
        c4.metric("Temps de réponse moyen", f"{avg_ms:.0f} ms" if avg_ms else "—")

        st.metric("Coût API cumulé (estimé)", f"${stats['total_cost_usd']:.4f}")

        if stats["most_used_documents"]:
            st.subheader("Documents les plus utilisés")
            for doc in stats["most_used_documents"]:
                st.write(f"- **{doc['original_filename']}** ({doc['chunk_count']} chunks)")


if not is_authenticated():
    render_login()
else:
    render_dashboard()
