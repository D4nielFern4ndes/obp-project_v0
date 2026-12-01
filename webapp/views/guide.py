"""Guide méthodologique : le problème, l’entrepôt, les méthodes et la lecture des résultats."""
from __future__ import annotations

from typing import Tuple

import streamlit as st

from obp.geometry import Evaluator

from ..charts import warehouse_chart
from ..common import METHODS, badges, fmt_ul, footer, get_instance, kpi_row, note, page_header, pct
from ..nav import link


_SUP = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")


def _bell(n: int) -> int:
    """Number of ways to split n orders into groups (Bell number)."""
    row = [1]
    for _ in range(n):
        new = [row[-1]]
        for v in row:
            new.append(new[-1] + v)
        row = new
    return row[0]


@st.cache_data(show_spinner=False)
def _best_pair(n: int = 30, C: int = 45) -> Tuple[int, int]:
    """Pair of orders (fitting in one cart) whose grouping saves the most distance."""
    inst = get_instance(dict(demand="UDD", n=n, C=C, k=3, routing="s_shape"))
    ev = Evaluator(inst, "s_shape")
    best, pair = -1.0, (0, 1)
    for a in range(inst.n):
        for b in range(a + 1, inst.n):
            if inst.sizes[a] + inst.sizes[b] <= C:
                la, lb = ev.length(frozenset([a])), ev.length(frozenset([b]))
                lab = ev.length(frozenset([a, b]))
                # a readable example: the joint tour is longer than each single tour
                if lab > max(la, lb) and la != lb and la + lb - lab > best:
                    best, pair = la + lb - lab, (a, b)
    return pair


def _problem() -> None:
    st.markdown("""
#### Le problème en une minute
Dans un entrepôt **« picker-to-parts »**, un préparateur pousse un chariot dans les allées pour prélever
les articles commandés. Les déplacements représentent **au moins la moitié** du temps de préparation.

Au lieu de faire **une tournée par commande**, on peut **regrouper plusieurs commandes** dans une même
tournée, tant que le chariot n’est pas plein. Le **problème de regroupement des commandes** (*order batching
problem*) consiste à choisir ces groupes pour que la **distance totale** soit la plus petite possible.
""")
    st.markdown("#### Exemple : regrouper deux commandes")
    scn = dict(demand="UDD", n=30, C=45, k=3, routing="s_shape")
    inst = get_instance(scn)
    a0, b0 = _best_pair()
    c1, c2 = st.columns(2)
    a = c1.selectbox("Commande A", range(inst.n), index=a0, format_func=lambda j: f"Commande {j + 1}",
                     key="g_a")
    b = c2.selectbox("Commande B", range(inst.n), index=b0, format_func=lambda j: f"Commande {j + 1}",
                     key="g_b")
    if a == b:
        st.warning("Choisissez deux commandes différentes.")
        return
    ev = Evaluator(inst, "s_shape")
    la, lb, lab = (ev.length(frozenset([a])), ev.length(frozenset([b])), ev.length(frozenset([a, b])))
    fits = inst.sizes[a] + inst.sizes[b] <= inst.C
    kpi_row([
        ("Tournée A seule", fmt_ul(la), f"{inst.sizes[a]} articles", False),
        ("Tournée B seule", fmt_ul(lb), f"{inst.sizes[b]} articles", False),
        ("A et B ensemble", fmt_ul(lab), f"{inst.sizes[a] + inst.sizes[b]} articles"
         + ("" if fits else " – dépasse le chariot !"), True),
        ("Économie", pct(100 * (la + lb - lab) / (la + lb)), fmt_ul(la + lb - lab) + " en moins", False),
    ])
    st.write("")
    view = st.segmented_control("Tournée dessinée", ["A seule", "B seule", "A et B ensemble"],
                                default="A et B ensemble", key="g_view")
    batch = {"A seule": [a], "B seule": [b]}.get(view or "", [a, b])
    st.altair_chart(warehouse_chart(inst, batch, "s_shape", height=430), width="content")
    st.caption("Ensemble, les allées communes ne sont parcourues qu’une fois : la tournée commune est bien plus "
               "courte que les deux tournées séparées mises bout à bout.")
    st.markdown("#### Pourquoi c’est difficile")
    st.write("Le nombre de façons de répartir les commandes en groupes explose avec leur nombre :")
    kpi_row([("10 commandes", f"{_bell(10):,}".replace(",", " "), "regroupements possibles", False),
             ("20 commandes", "≈ 5 × 10¹³", "regroupements possibles", False),
             ("60 commandes", "≈ 10" + str(len(str(_bell(60))) - 1).translate(_SUP), "regroupements possibles",
              True)])
    st.write("")
    note("Même un ordinateur très rapide ne peut pas tout essayer : on utilise des **heuristiques** "
         "(règles intelligentes) et des **métaheuristiques** (stratégies d’exploration) qui trouvent de "
         "très bonnes solutions en quelques secondes. Le problème est dit **NP-difficile**.")


def _warehouse() -> None:
    st.markdown("""
#### L’entrepôt modélisé
- Par défaut, **10 allées** parallèles de **90 emplacements** (45 de chaque côté) : 900 produits différents.
  Dans un scénario « Personnalisé », vous pouvez choisir le nombre d’allées et d’emplacements.
- Une **allée transversale** à l’avant et une à l’arrière ; le **dépôt** est devant la première allée.
- Chaque commande contient **5 à 25 articles** ; le chariot a une **capacité** de 25 à 120 articles (45 dans
  la plupart des scénarios prêts).
- **Demande uniforme** : tous les produits sont aussi demandés. **Demande par classes** : 10 % des produits
  représentent 52 % de la demande et sont rangés au plus près du dépôt (la première allée, dans l’entrepôt
  par défaut).
- Distances calculées en **unités de longueur (UL)** : 1 UL = la largeur d’un emplacement. L’application les
  affiche en mètres (1 emplacement = 1 m par défaut) ; le bouton **« Unités »** en haut de chaque page permet de
  changer cette largeur, la vitesse de marche, ou de revenir aux UL.
""")
    st.markdown("#### Deux règles de parcours")
    scn = dict(demand="UDD", n=30, C=45, k=3, routing="s_shape")
    inst = get_instance(scn)
    batch = list(_best_pair())
    c1, c2 = st.columns(2)
    for col, routing, title, text in (
            (c1, "s_shape", "En S (S-shape)",
             "Le préparateur traverse **entièrement** chaque allée où il y a un article, en zigzag. "
             "Simple à suivre, c’est la règle la plus utilisée en pratique."),
            (c2, "largest_gap", "Plus grand écart (largest gap)",
             "Dans les allées du milieu, il entre et ressort **du même côté**, en évitant la plus grande "
             "portion sans article. Souvent plus court quand il y a peu d’articles par allée.")):
        with col:
            length = Evaluator(inst, routing).length(frozenset(batch))
            st.markdown(f"**{title}** : {fmt_ul(length)}")
            st.caption(text.replace("**", ""))
            st.altair_chart(warehouse_chart(inst, batch, routing, height=380), width="content")


def _methods() -> None:
    st.markdown("#### Les méthodes, de la plus simple à la plus poussée")
    st.write("Toutes cherchent la même chose : des groupes de commandes qui tiennent dans le chariot et "
             "font marcher le moins possible. Elles diffèrent par leur façon de chercher.")
    family = None
    for key, m in METHODS.items():
        if m["family"] != family:
            family = m["family"]
            st.markdown(f"**{family}**")
        with st.expander(m["name"]):
            st.markdown(badges(key), unsafe_allow_html=True)
            st.markdown(f"{m['idea']}\n\n*Image : {m['analogy']}*\n\n**Quand l’utiliser.** {m['role']}")
    st.markdown("#### Quelle méthode choisir ?")
    st.markdown("""
- **Pour un résultat immédiat** : C&W(ii), déjà bien meilleur qu’un regroupement au hasard (FCFS).
- **Pour le meilleur compromis qualité / temps** : la **recherche tabou**, quelques secondes pour 60 commandes.
- **Pour aller un peu plus loin** : la **matheuristique**, jamais moins bonne que le tabou, mais plus lente.
- **Pour connaître l’optimum** sur un petit cas (≤ 30 commandes) : le **modèle exact**.
""")


def _matheuristic() -> None:
    st.markdown("#### Recycler les tournées vues pendant la recherche")
    st.write("La recherche tabou teste des milliers de tournées mais ne garde que la meilleure solution. "
             "La matheuristique mémorise les bonnes tournées rencontrées en chemin, puis demande à un solveur "
             "d’optimisation de les recombiner au mieux.")
    st.graphviz_chart("""
digraph G { rankdir=LR; bgcolor="transparent";
 node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=11, color="#A9BCC9"];
 a [label="1. Recherche tabou", fillcolor="#E8EDF0"];
 b [label="2. Mémoire de tournées\\n(800 au plus)", fillcolor="#E8EDF0"];
 c [label="3. Solveur HiGHS :\\nmeilleure combinaison\\nde tournées", fillcolor="#FFF4CC"];
 d [label="4. Garder la meilleure\\nsolution (jamais moins\\nbonne que le tabou)", fillcolor="#E8EDF0"];
 a -> b -> c -> d; }
""")
    st.markdown("Le solveur résout un **modèle de partitionnement** limité aux tournées mémorisées :")
    st.latex(r"\min \sum_{i \in P} l_i\,x_i \quad \text{avec} \quad \sum_{i \in P} a_{ij}\,x_i = 1 \;\; \forall j, \qquad x_i \in \{0,1\}")
    st.caption("x_i = 1 si la tournée i est choisie ; l_i = sa longueur ; a_ij = 1 si la tournée i contient la "
               "commande j. Chaque commande doit être dans exactement une tournée choisie.")
    st.markdown("""
**Pourquoi elle n’est jamais moins bonne que le tabou.** Les tournées de la meilleure solution du tabou font
partie de la mémoire : le solveur peut toujours les reprendre telles quelles, et ne propose autre chose que
s’il trouve plus court.

**Ce qu’elle coûte.** Du temps : le solveur est limité à 20 secondes par appel. Sur une grande journée, il
peut s’arrêter avant d’avoir prouvé qu’il a trouvé la meilleure combinaison ; la solution reste valide.

**Les réglages possibles** (dans « Réglages avancés ») : quelles tournées mémoriser, et à quel moment appeler
le solveur. Le réglage proposé par défaut convient dans la plupart des cas.
""")
    link("simulate", "L’essayer sur une journée", ":material/play_circle:")


def _reading() -> None:
    st.markdown("#### Les indicateurs affichés")
    st.markdown("""
| Indicateur | Ce qu’il mesure | Comment le lire |
|---|---|---|
| **Distance totale** | La somme des longueurs de toutes les tournées | Plus c’est petit, mieux c’est : c’est le critère qui désigne la meilleure méthode |
| **Gain du regroupement** | La marche évitée par rapport à une tournée par commande | 60 % = le préparateur marche 60 % de moins que s’il préparait chaque commande seule |
| **Écart au meilleur** | Dans une comparaison, la marche en plus par rapport à la meilleure méthode | 0 % = la meilleure ; 2 % = 2 % de marche en plus |
| **Nombre de tournées** | Combien de fois le préparateur part du dépôt | Dépend surtout de la capacité du chariot |
| **Temps de calcul** | Le temps pris par l’ordinateur | Compromis qualité / rapidité |
| **Solution vérifiée** | Chaque commande dans une seule tournée, capacité respectée | ✅ = solution valide |
""")
    st.latex(r"\text{Gain du regroupement} = 100 \times \frac{d_{\text{une tournée par commande}} - d_{\text{méthode}}}"
             r"{d_{\text{une tournée par commande}}}")
    st.latex(r"\text{Écart au meilleur} = 100 \times \frac{d_{\text{méthode}} - d_{\text{meilleure}}}{d_{\text{meilleure}}}")
    st.markdown("""
**Courbe de convergence.** Elle montre la meilleure distance trouvée au fil du temps : une courbe qui
descend vite puis s’aplatit signifie que la méthode a trouvé l’essentiel du gain rapidement.

**Comparer équitablement.** Une comparaison n’a de sens que sur les **mêmes commandes** : c’est ce que fait la
page « Comparer des scénarios ». Pour savoir si une méthode est vraiment meilleure, répétez l’essai sur
plusieurs journées (changez le numéro de tirage dans « Personnalisé ») : un écart qui se répète est plus
fiable qu’un écart observé une seule fois.
""")


def _protocol() -> None:
    st.markdown("""
#### Ce que le modèle suppose
1. **Un préparateur, un chariot** : chaque tournée part du dépôt et y revient, sans dépasser la capacité.
2. **Capacité en nombre d’articles** : le poids et le volume ne sont pas pris en compte.
3. **Distances seulement** : le temps de prélèvement sur l’étagère et l’attente ne sont pas comptés.
4. **Pas d’embouteillage** : plusieurs préparateurs ne se gênent pas dans les allées.
5. **Commandes connues à l’avance** : toutes les commandes de la journée sont disponibles au départ.

#### Comment les résultats sont garantis
- Chaque solution est **contrôlée** : chaque commande est dans une seule tournée et aucun chariot ne déborde.
- Les distances sont **recalculées** indépendamment de la méthode qui a produit la solution.
- Une même graine aléatoire donne **toujours le même résultat** : un calcul peut être refait à l’identique.

#### Limites à garder en tête
- Les commandes générées suivent des règles simples (5 à 25 articles, demande uniforme ou par classes) : pour
  une décision réelle, importez vos propres commandes.
- Les temps de calcul dépendent de l’ordinateur ; ils sont plus longs sur le serveur en ligne.
- Le modèle exact n’est proposé que sur de petites journées, car son temps de calcul explose avec la taille.
""")


def _glossary() -> None:
    terms = {
        "Commande": "Liste d’articles demandés par un client (ici 5 à 25 articles).",
        "Tournée (lot, batch)": "Groupe de commandes préparées en un seul passage avec le chariot.",
        "Capacité du chariot": "Nombre maximal d’articles par tournée.",
        "Dépôt": "Point de départ et d’arrivée de chaque tournée.",
        "Règle de parcours (routage)": "Façon dont le préparateur circule dans les allées (en S, plus grand écart).",
        "Heuristique": "Règle de calcul rapide qui donne une bonne solution, sans garantie d’optimalité.",
        "Métaheuristique": "Stratégie générale d’exploration qui améliore une solution pas à pas (tabou, ILS, ABHC).",
        "Matheuristique": "Combinaison d’une métaheuristique et d’un modèle d’optimisation mathématique.",
        "Optimum local": "Solution qu’aucune petite modification n’améliore, sans être forcément la meilleure.",
        "Solveur": "Logiciel qui résout un modèle mathématique (ici HiGHS).",
        "UL (unité de longueur)": "Unité de distance des calculs : la largeur d’un emplacement de stockage. Convertie en mètres à l’affichage.",
        "C&W(ii)": "Heuristique d’économies de Clarke et Wright : regroupe d’abord les commandes qui partagent le plus de chemin.",
        "Gain du regroupement": "Marche évitée en regroupant les commandes, par rapport à une tournée par commande.",
        "Graine aléatoire": "Nombre qui fixe le hasard d’une méthode : même graine, même résultat.",
    }
    st.markdown("#### Glossaire")
    q = st.text_input("Chercher un terme", key="g_q", placeholder="Par exemple : tournée, solveur…")
    shown = {t: d for t, d in terms.items() if not q or q.lower() in (t + " " + d).lower()}
    if not shown:
        st.caption("Aucun terme ne correspond. Essayez un mot plus court.")
    for t, d in shown.items():
        st.markdown(f"**{t}**  \n{d}")


CHAPTERS = {"Le problème": _problem, "L’entrepôt et les parcours": _warehouse, "Les méthodes": _methods,
            "La matheuristique": _matheuristic, "Lire les résultats": _reading,
            "Hypothèses et limites": _protocol, "Glossaire": _glossary}
NAMES = list(CHAPTERS)


def _goto(i: int) -> None:
    st.session_state["guide_ch"] = NAMES[i]


def render() -> None:
    page_header("Guide méthodologique",
                "Tout ce qu’il faut pour utiliser l’application et comprendre les résultats, sans prérequis. "
                "Sept chapitres courts, à lire dans l’ordre ou séparément.")
    nav, body = st.columns([1, 3.4], gap="large")
    with nav:
        ch = st.radio("Chapitres", NAMES, key="guide_ch", format_func=lambda c: f"{NAMES.index(c) + 1}. {c}")
    i = NAMES.index(ch)
    with body:
        CHAPTERS[ch]()
        st.write("")
        st.divider()
        c1, c2 = st.columns(2)
        if i > 0:
            c1.button(f"Précédent : {NAMES[i - 1]}", icon=":material/arrow_back:", on_click=_goto, args=(i - 1,),
                      key="g_prev")
        if i < len(NAMES) - 1:
            with c2:
                st.button(f"Suivant : {NAMES[i + 1]}", icon=":material/arrow_forward:", on_click=_goto,
                          args=(i + 1,), key="g_next", type="primary")
        else:
            with c2:
                link("simulate", "Passer à la pratique : simuler un scénario", ":material/play_circle:")
    footer()
