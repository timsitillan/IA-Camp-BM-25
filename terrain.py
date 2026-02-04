import streamlit as st
import pandas as pd
from duckduckgo_search import DDGS
import requests
from geopy.distance import geodesic
import time

# --- CONFIGURATION ---
st.set_page_config(page_title="ScoutHunter V9 - Logistique", page_icon="⚜️", layout="wide")

# --- CSS ---
st.markdown("""
    <style>
    .stButton>button { width: 100%; border-radius: 8px; background-color: #2E8B57; color: white; }
    .card-web { background-color: white; padding: 15px; border-radius: 10px; margin-bottom: 10px; border: 1px solid #ddd; }
    .score-badge { font-size: 0.8em; padding: 3px 8px; border-radius: 10px; color: white; font-weight: bold; }
    .bg-green { background-color: #2E8B57; }
    .bg-orange { background-color: #f39c12; }
    .bg-gray { background-color: #95a5a6; }
    a { color: #2E8B57; text-decoration: none; font-weight: bold; }
    </style>
    """, unsafe_allow_html=True)

# --- BLACKLIST SITES INUTILES ---
BLACKLIST = ["zhihu.com", "pinterest", "tiktok", "twitter", "instagram", "facebook", "linkedin", "tripadvisor",
             "booking.com"]

# --- INITIALISATION ---
if 'data' not in st.session_state:
    st.session_state.data = {}


# --- FONCTIONS ---

def get_city_coords(city):
    try:
        url = f"https://geo.api.gouv.fr/communes?nom={city}&fields=nom,code,centre,codeDepartement&boost=population&limit=1"
        r = requests.get(url)
        if r.status_code == 200 and len(r.json()) > 0:
            d = r.json()[0]
            lon, lat = d['centre']['coordinates']
            return {"name": d['nom'], "lat": lat, "lon": lon, "dept": d['codeDepartement']}
    except:
        return None
    return None


def get_mairie_contact(code_insee):
    try:
        url = f"https://etablissements-publics.api.gouv.fr/v3/communes/{code_insee}/mairie"
        r = requests.get(url)
        props = r.json()['features'][0]['properties']
        return {
            "tel": props.get('telephone', 'Non trouvé'),
            "email": props.get('email', 'Non trouvé'),
            "adresse": props.get('adresses', [{'lignes': ['']}])[0]['lignes'][0]
        }
    except:
        return {"tel": "?", "email": "?", "adresse": "?"}


def search_web_balanced(city):
    results = []
    queries = [
        f"terrain scout location {city}",
        f"ferme accueil groupe {city}",
        f"location pré événement {city}",
        f"terrain agricole location {city}",
        f"maison familiale rurale location {city}"
    ]
    seen = set()

    with DDGS() as ddgs:
        for q in queries:
            try:
                hits = ddgs.text(q, region='fr-fr', max_results=3)
                if hits:
                    for h in hits:
                        link = h['href']
                        if not any(bad in link for bad in BLACKLIST) and link not in seen:
                            seen.add(link)

                            txt = (h['title'] + h['body']).lower()
                            score = 0
                            if "hectare" in txt or "ha " in txt: score += 3
                            if "eau" in txt: score += 2
                            if "scout" in txt: score += 2
                            if "plat" in txt or "pré" in txt: score += 1
                            score = min(score, 10)

                            css = "bg-green" if score >= 5 else "bg-orange" if score >= 2 else "bg-gray"

                            results.append({
                                "title": h['title'],
                                "body": h['body'],
                                "link": link,
                                "score": score,
                                "css": css
                            })
            except:
                pass
    return sorted(results, key=lambda x: x['score'], reverse=True)


def search_mairies_list(center, radius, max_pop):
    url = f"https://geo.api.gouv.fr/departements/{center['dept']}/communes?geometry=centre&fields=nom,code,centre,population&format=json"
    res = []
    try:
        r = requests.get(url)
        communes = r.json()

        for c in communes:
            pop = c.get('population', 99999)
            if pop > max_pop: continue

            if 'centre' in c and 'coordinates' in c['centre']:
                c_lon, c_lat = c['centre']['coordinates']
                dist = geodesic((center['lat'], center['lon']), (c_lat, c_lon)).km

                if dist <= radius:
                    res.append({
                        "Nom": c['nom'],
                        "Code": c['code'],
                        "Population": pop,
                        "Distance": round(dist, 1)
                    })
    except:
        return []
    return sorted(res, key=lambda x: x['Distance'])


def get_full_email(ville, chef, dates, pax):
    return f"""Objet : Demande de terrain - Camp Scout EEIF - Été 2026

Bonjour,

Je me permets de vous contacter dans le cadre de l’organisation d’un camp scout d’été 2026 et afin de solliciter votre aide et vos conseils.
Je m’appelle {chef} et je suis responsable et chef de camp au sein des Éclaireuses et Éclaireurs Israélites de France (EEIF).

Nous sommes actuellement à la recherche d’un terrain dans le secteur de {ville} et des communes environnantes, afin d’y accueillir notre camp d’été, qui réunira environ {pax} personnes, sur la période du {dates}.

Dans ce cadre, je souhaitais savoir si la mairie serait en mesure de nous orienter vers :
- des propriétaires privés / agriculteurs,
- ou éventuellement un terrain communal.

Critères souhaités :
- Surface ~3 hectares (isolé, gestion libre)
- Arrivée d’eau potable + électricité
- Possibilité de feu et trous (sanitaires)
- Lieu de repli fermé à proximité (< 15 min)

Nous favorisons l'économie locale (boulangerie, primeurs) et respectons scrupuleusement les lieux.

Je vous remercie par avance pour l’attention portée à ma demande.

Bien respectueusement,

{chef}
Responsable & Chef de camp EEIF"""


# --- INTERFACE ---

st.title("🏕️IA- Camp BM 25 Illan, Aviva et Léa EEIF")

with st.sidebar:
    st.header("Paramètres")
    city_in = st.text_input("Ville cible", "Cluny")
    rad_in = st.slider("Rayon (km)", 5, 50, 15)
    pop_in = st.select_slider("Habitants Max", options=[500, 2000, 5000, 10000], value=2000)

    st.markdown("---")
    st.header("Infos Mail")
    chef_name = st.text_input("Chef", "Illan Timsit")
    dates_camp = st.text_input("Dates", "29 juin au 27 juillet 2026")
    nb_p = st.text_input("Pax", "100")

    launch = st.button("LANCER LA RECHERCHE", type="primary")

# LOGIQUE
if launch:
    with st.spinner(f"Recherche sur {city_in}..."):
        coords = get_city_coords(city_in)
        if coords:
            web = search_web_balanced(city_in)
            mairies = search_mairies_list(coords, rad_in, pop_in)

            st.session_state.data = {
                "city": coords['name'],
                "web": web,
                "mairies": mairies,
                "coords": coords
            }
        else:
            st.error("Ville introuvable.")

# AFFICHAGE
if 'city' in st.session_state.data:
    d = st.session_state.data

    st.success(f"Résultats pour {d['city']} ({len(d['mairies'])} mairies)")

    # 3 Nouveaux onglets utiles
    tab1, tab2, tab3 = st.tabs(["🏛️ Mairies & Contacts", "📥 Export Excel", "🌐 Offres Web"])

    # --- ONGLET 1 : MAIRIES (Avec liens satellite) ---
    with tab1:
        if d['mairies']:
            c1, c2 = st.columns([1, 2])
            with c1:
                names = [m['Nom'] for m in d['mairies']]
                sel = st.selectbox("Sélectionner une commune", names)
                m_info = next(m for m in d['mairies'] if m['Nom'] == sel)

            with c2:
                contact = get_mairie_contact(m_info['Code'])

                # LIENS INTELLIGENTS
                maps_link = f"https://www.google.com/maps/search/?api=1&query=Mairie+de+{sel.replace(' ', '+')}+France"
                hopital_link = f"https://www.google.com/maps/search/Hôpital+près+de+{sel.replace(' ', '+')}"

                st.markdown(f"""
                <div style="background:#e8f5e9; padding:15px; border-radius:10px; margin-bottom:15px;">
                    <h3 style="margin-top:0;">{sel} (à {m_info['Distance']} km)</h3>
                    <p>📞 <b>{contact['tel']}</b><br>
                    📧 <a href="mailto:{contact['email']}">{contact['email']}</a><br>
                    📍 {contact['adresse']}</p>
                    <hr>
                    <p><b>🔍 Inspection & Sécurité :</b><br>
                    🌍 <a href="{maps_link}" target="_blank">Voir sur Google Satellite</a> (Vérifier isolement)<br>
                    🏥 <a href="{hopital_link}" target="_blank">Trouver l'hôpital le plus proche</a></p>
                </div>
                """, unsafe_allow_html=True)

                mail_content = get_full_email(sel, chef_name, dates_camp, nb_p)
                st.text_area("Copier le texte :", mail_content, height=350)
        else:
            st.warning("Pas de mairies trouvées.")

    # --- ONGLET 2 : EXPORT EXCEL ---
    with tab2:
        st.subheader("📋 Tableau de suivi des appels")
        st.write("Téléchargez cette liste pour la partager avec votre maîtrise et cocher les réponses.")

        if d['mairies']:
            # On prépare un tableau propre
            df_export = pd.DataFrame(d['mairies'])
            df_export = df_export[['Nom', 'Distance', 'Population']]
            # On ajoute des colonnes vides pour le suivi papier
            df_export['Téléphone'] = ""
            df_export['Statut (Oui/Non)'] = ""
            df_export['Commentaire'] = ""

            # Conversion CSV
            csv = df_export.to_csv(index=False).encode('utf-8')

            st.download_button(
                label="📥 Télécharger la liste (Excel/CSV)",
                data=csv,
                file_name=f"Prospection_Terrains_{d['city']}.csv",
                mime="text/csv",
            )

            st.dataframe(df_export)
        else:
            st.warning("Aucune donnée à exporter.")

    # --- ONGLET 3 : WEB ---
    with tab3:
        if d['web']:
            for w in d['web']:
                st.markdown(f"""
                <div class="card-web">
                    <div style="display:flex; justify-content:space-between;">
                        <b><a href="{w['link']}" target="_blank">{w['title']}</a></b>
                        <span class="score-badge {w['css']}">Note: {w['score']}/10</span>
                    </div>
                    <p style="color:#555; margin-top:5px;">{w['body']}</p>
                    <small>🔗 <a href="{w['link']}" target="_blank">Voir le site</a></small>
                </div>
                """, unsafe_allow_html=True)
        else:
            st.warning("Aucune offre web trouvée.")

else:
    st.info("Entrez une ville et lancez la recherche.")