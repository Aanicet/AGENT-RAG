import streamlit as st

from utils.api_client import (
    APIError,
    create_user,
    current_user,
    delete_user,
    is_authenticated,
    list_users,
    login_history,
    reset_password,
    update_user,
)

st.set_page_config(page_title="Administration — Ceiba RAG Agent", page_icon="👥", layout="wide")

if not is_authenticated():
    st.warning("Veuillez vous connecter depuis la page d'accueil.")
    st.stop()

if current_user().get("role") != "admin":
    st.error("Accès réservé aux administrateurs.")
    st.stop()

st.title("👥 Gestion des utilisateurs")

with st.expander("➕ Créer un utilisateur"):
    with st.form("create_user_form", clear_on_submit=True):
        col1, col2 = st.columns(2)
        with col1:
            new_email = st.text_input("Email")
            new_password = st.text_input("Mot de passe", type="password")
        with col2:
            new_name = st.text_input("Nom complet")
            new_role = st.selectbox("Rôle", ["user", "admin"])
        submitted = st.form_submit_button("Créer", type="primary")

    if submitted:
        try:
            create_user(new_email, new_name, new_password, new_role)
            st.toast(f"Utilisateur {new_email} créé avec succès")
            st.rerun()
        except APIError as exc:
            st.error(exc.detail)

st.divider()

try:
    users = list_users()
except APIError as exc:
    st.error(f"Impossible de charger les utilisateurs : {exc.detail}")
    st.stop()

st.caption(f"{len(users)} utilisateur(s)")

for user in users:
    with st.container(border=True):
        col1, col2, col3, col4 = st.columns([3, 1.5, 1.5, 2])
        with col1:
            status_icon = "🟢" if user["is_active"] else "🔴"
            role_icon = "👑" if user["role"] == "admin" else "👤"
            st.markdown(f"**{status_icon} {role_icon} {user['full_name']}**")
            st.caption(user["email"])
        with col2:
            new_role = st.selectbox(
                "Rôle", ["user", "admin"], index=["user", "admin"].index(user["role"]), key=f"role_{user['id']}"
            )
            if new_role != user["role"]:
                if st.button("Appliquer", key=f"apply_role_{user['id']}"):
                    try:
                        update_user(user["id"], role=new_role)
                        st.toast("Rôle mis à jour")
                        st.rerun()
                    except APIError as exc:
                        st.error(exc.detail)
        with col3:
            active_label = "Désactiver" if user["is_active"] else "Activer"
            if st.button(active_label, key=f"toggle_active_{user['id']}"):
                try:
                    update_user(user["id"], is_active=not user["is_active"])
                    st.toast("Statut mis à jour")
                    st.rerun()
                except APIError as exc:
                    st.error(exc.detail)

            if st.button("🗑️ Supprimer", key=f"delete_{user['id']}"):
                try:
                    delete_user(user["id"])
                    st.toast("Utilisateur supprimé")
                    st.rerun()
                except APIError as exc:
                    st.error(exc.detail)
        with col4:
            with st.popover("🔑 Réinitialiser mot de passe", use_container_width=True):
                new_pw = st.text_input(
                    "Nouveau mot de passe", type="password", key=f"newpw_{user['id']}", label_visibility="collapsed"
                )
                if st.button("Confirmer", key=f"confirm_pw_{user['id']}"):
                    if len(new_pw) < 8:
                        st.error("Le mot de passe doit contenir au moins 8 caractères.")
                    else:
                        try:
                            reset_password(user["id"], new_pw)
                            st.toast("Mot de passe réinitialisé")
                        except APIError as exc:
                            st.error(exc.detail)

            if st.button("📜 Historique de connexion", key=f"history_{user['id']}"):
                st.session_state[f"show_history_{user['id']}"] = not st.session_state.get(
                    f"show_history_{user['id']}", False
                )

        if st.session_state.get(f"show_history_{user['id']}"):
            try:
                logs = login_history(user["id"])
                if logs:
                    st.dataframe(
                        [
                            {
                                "Date": log["created_at"],
                                "IP": log["ip_address"] or "—",
                                "Succès": "✅" if log["success"] else "❌",
                            }
                            for log in logs
                        ],
                        use_container_width=True,
                        hide_index=True,
                    )
                else:
                    st.caption("Aucune connexion enregistrée.")
            except APIError as exc:
                st.error(exc.detail)
