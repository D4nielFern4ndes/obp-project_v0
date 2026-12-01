"""Guide méthodologique : le problème, l’entrepôt, les méthodes et la lecture des résultats."""
from __future__ import annotations

from typing import Tuple

import streamlit as st

from obp.geometry import Evaluator

from ..charts import warehouse_chart
from ..common import METHODS, badges, fmt_ul, footer, get_instance, is_en, keep, kpi_row, note, page_header, pct, t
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
    st.markdown(t("""
#### Le problème en une minute
Dans un entrepôt **« picker-to-parts »**, un préparateur pousse un chariot dans les allées pour prélever
les articles commandés. Les déplacements représentent **au moins la moitié** du temps de préparation.

Au lieu de faire **une tournée par commande**, on peut **regrouper plusieurs commandes** dans une même
tournée, tant que le chariot n’est pas plein. Le **problème de regroupement des commandes** (*order batching
problem*) consiste à choisir ces groupes pour que la **distance totale** soit la plus petite possible.
""", """
#### The problem in one minute
In a **picker-to-parts** warehouse, a picker pushes a cart through the aisles to collect the items ordered.
Travelling takes **at least half** of the picking time.

Instead of making **one tour per order**, several orders can be **batched** in the same tour, as long as the
cart is not full. The **order batching problem** is to choose these groups so that the **total distance** is
as small as possible.
"""))
    st.markdown(t("#### Exemple : regrouper deux commandes", "#### Example: batching two orders"))
    scn = dict(demand="UDD", n=30, C=45, k=3, routing="s_shape")
    inst = get_instance(scn)
    a0, b0 = _best_pair()
    c1, c2 = st.columns(2)
    word = t("Commande", "Order")
    a = c1.selectbox(f"{word} A", range(inst.n), **keep("g_a", index=a0), format_func=lambda j: f"{word} {j + 1}", key="g_a")
    b = c2.selectbox(f"{word} B", range(inst.n), **keep("g_b", index=b0), format_func=lambda j: f"{word} {j + 1}", key="g_b")
    if a == b:
        st.warning(t("Choisissez deux commandes différentes.", "Choose two different orders."))
        return
    ev = Evaluator(inst, "s_shape")
    la, lb, lab = (ev.length(frozenset([a])), ev.length(frozenset([b])), ev.length(frozenset([a, b])))
    fits = inst.sizes[a] + inst.sizes[b] <= inst.C
    items = t("articles", "items")
    kpi_row([
        (t("Tournée A seule", "Tour A alone"), fmt_ul(la), f"{inst.sizes[a]} {items}", False),
        (t("Tournée B seule", "Tour B alone"), fmt_ul(lb), f"{inst.sizes[b]} {items}", False),
        (t("A et B ensemble", "A and B together"), fmt_ul(lab), f"{inst.sizes[a] + inst.sizes[b]} {items}"
         + ("" if fits else t(" – dépasse le chariot !", " – exceeds the cart!")), True),
        (t("Économie", "Saving"), pct(100 * (la + lb - lab) / (la + lb)),
         fmt_ul(la + lb - lab) + t(" en moins", " less"), False),
    ])
    st.write("")
    views = {"a": t("A seule", "A alone"), "b": t("B seule", "B alone"), "ab": t("A et B ensemble", "A and B together")}
    if st.session_state.get("g_view") not in views:          # old values were French labels
        st.session_state.pop("g_view", None)
    view = st.segmented_control(t("Tournée dessinée", "Tour drawn"), list(views), **keep("g_view", default="ab"), key="g_view",
                                format_func=views.get)
    batch = {"a": [a], "b": [b]}.get(view or "", [a, b])
    st.altair_chart(warehouse_chart(inst, batch, "s_shape", height=430), width="content")
    st.caption(t("Ensemble, les allées communes ne sont parcourues qu’une fois : la tournée commune est bien plus "
                 "courte que les deux tournées séparées mises bout à bout.",
                 "Together, the shared aisles are walked only once: the joint tour is much shorter than the two "
                 "separate tours put end to end."))
    st.markdown(t("#### Pourquoi c’est difficile", "#### Why it is hard"))
    st.write(t("Le nombre de façons de répartir les commandes en groupes explose avec leur nombre :",
               "The number of ways to split the orders into groups explodes with their number:"))
    poss = t("regroupements possibles", "possible batchings")
    sep = "," if is_en() else " "
    kpi_row([(t("10 commandes", "10 orders"), f"{_bell(10):,}".replace(",", sep), poss, False),
             (t("20 commandes", "20 orders"), "≈ 5 × 10¹³", poss, False),
             (t("60 commandes", "60 orders"), "≈ 10" + str(len(str(_bell(60))) - 1).translate(_SUP), poss, True)])
    st.write("")
    note(t("Même un ordinateur très rapide ne peut pas tout essayer : on utilise des **heuristiques** "
           "(règles intelligentes) et des **métaheuristiques** (stratégies d’exploration) qui trouvent de "
           "très bonnes solutions en quelques secondes. Le problème est dit **NP-difficile**.",
           "Even a very fast computer cannot try everything: we use **heuristics** (clever rules) and "
           "**metaheuristics** (exploration strategies) that find very good solutions in a few seconds. The "
           "problem is said to be **NP-hard**."))


def _warehouse() -> None:
    st.markdown(t("""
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
""", """
#### The warehouse model
- By default, **10** parallel **aisles** of **90 locations** (45 on each side): 900 different products.
  In a “Custom” scenario, you can choose the number of aisles and locations.
- One **cross aisle** at the front and one at the back; the **depot** is in front of the first aisle.
- Each order contains **5 to 25 items**; the cart has a **capacity** of 25 to 120 items (45 in most ready-made
  scenarios).
- **Uniform demand**: every product is requested equally often. **Class-based demand**: 10% of the products
  make up 52% of the demand and are stored closest to the depot (the first aisle, in the default warehouse).
- Distances are computed in **length units (LU)**: 1 LU = the width of one location. The app shows them in
  metres (1 location = 1 m by default); the **“Units”** button at the top of each page lets you change this
  width, the walking speed, or go back to LU.
"""))
    st.markdown(t("#### Deux règles de parcours", "#### Two routing rules"))
    scn = dict(demand="UDD", n=30, C=45, k=3, routing="s_shape")
    inst = get_instance(scn)
    batch = list(_best_pair())
    c1, c2 = st.columns(2)
    for col, routing, title, text in (
            (c1, "s_shape", t("En S (S-shape)", "S-shape"),
             t("Le préparateur traverse entièrement chaque allée où il y a un article, en zigzag. "
               "Simple à suivre, c’est la règle la plus utilisée en pratique.",
               "The picker walks through every aisle that holds an item from end to end, zigzagging. Easy to "
               "follow, it is the rule used most in practice.")),
            (c2, "largest_gap", t("Plus grand écart (largest gap)", "Largest gap"),
             t("Dans les allées du milieu, il entre et ressort du même côté, en évitant la plus grande "
               "portion sans article. Souvent plus court quand il y a peu d’articles par allée.",
               "In the middle aisles, the picker enters and leaves from the same side, skipping the largest "
               "stretch without items. Often shorter when there are few items per aisle."))):
        with col:
            length = Evaluator(inst, routing).length(frozenset(batch))
            st.markdown(f"**{title}**{t(' :', ':')} {fmt_ul(length)}")
            st.caption(text)
            st.altair_chart(warehouse_chart(inst, batch, routing, height=380), width="content")


def _methods() -> None:
    st.markdown(t("#### Les méthodes, de la plus simple à la plus poussée",
                  "#### The methods, from the simplest to the most advanced"))
    st.write(t("Toutes cherchent la même chose : des groupes de commandes qui tiennent dans le chariot et "
               "font marcher le moins possible. Elles diffèrent par leur façon de chercher.",
               "They all look for the same thing: groups of orders that fit in the cart and make the picker walk "
               "as little as possible. They differ in how they search."))
    family = None
    for key, m in METHODS.items():
        if m["family"] != family:
            family = m["family"]
            st.markdown(f"**{family}**")
        with st.expander(m["name"]):
            st.markdown(badges(key), unsafe_allow_html=True)
            st.markdown(t(f"{m['idea']}\n\n*Image : {m['analogy']}*\n\n**Quand l’utiliser.** {m['role']}",
                          f"{m['idea']}\n\n*Picture it: {m['analogy']}*\n\n**When to use it.** {m['role']}"))
    st.markdown(t("#### Quelle méthode choisir ?", "#### Which method to choose?"))
    st.markdown(t("""
- **Pour un résultat immédiat** : C&W(ii), déjà bien meilleur qu’un regroupement au hasard (FCFS).
- **Pour le meilleur compromis qualité / temps** : la **recherche tabou**, quelques secondes pour 60 commandes.
- **Pour aller un peu plus loin** : la **matheuristique**, jamais moins bonne que le tabou, mais plus lente.
- **Pour connaître l’optimum** sur un petit cas (≤ 30 commandes) : le **modèle exact**.
""", """
- **For an immediate result**: C&W(ii), already much better than batching in order of arrival (FCFS).
- **For the best balance between quality and time**: **tabu search**, a few seconds for 60 orders.
- **To go a little further**: the **matheuristic**, never worse than tabu search, but slower.
- **To know the optimum** on a small case (≤ 30 orders): the **exact model**.
"""))
    st.caption(t("Le bouton « Quelle méthode pour moi ? » de la page « Simuler » fait ce choix pour vous en deux "
                 "questions.", "The “Which method for me?” button on the “Simulate” page makes this choice for you "
                               "in two questions."))


def _matheuristic() -> None:
    st.markdown(t("#### Recycler les tournées vues pendant la recherche", "#### Recycling the tours seen during the search"))
    st.write(t("La recherche tabou teste des milliers de tournées mais ne garde que la meilleure solution. "
               "La matheuristique mémorise les bonnes tournées rencontrées en chemin, puis demande à un solveur "
               "d’optimisation de les recombiner au mieux.",
               "Tabu search tests thousands of tours but keeps only the best solution. The matheuristic remembers "
               "the good tours met along the way, then asks an optimisation solver to recombine them as well as "
               "possible."))
    labels = (("1. Recherche tabou", "2. Mémoire de tournées\\n(800 au plus)",
               "3. Solveur HiGHS :\\nmeilleure combinaison\\nde tournées",
               "4. Garder la meilleure\\nsolution (jamais moins\\nbonne que le tabou)") if not is_en() else
              ("1. Tabu search", "2. Memory of tours\\n(800 at most)", "3. HiGHS solver:\\nbest combination\\nof tours",
               "4. Keep the best\\nsolution (never worse\\nthan tabu search)"))
    st.graphviz_chart(f"""
digraph G {{ rankdir=LR; bgcolor="transparent";
 node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=11, color="#A9BCC9"];
 a [label="{labels[0]}", fillcolor="#E8EDF0"];
 b [label="{labels[1]}", fillcolor="#E8EDF0"];
 c [label="{labels[2]}", fillcolor="#FFF4CC"];
 d [label="{labels[3]}", fillcolor="#E8EDF0"];
 a -> b -> c -> d; }}
""")
    st.markdown(t("Le solveur résout un **modèle de partitionnement** limité aux tournées mémorisées :",
                  "The solver solves a **set partitioning model** restricted to the remembered tours:"))
    st.latex(r"\min \sum_{i \in P} l_i\,x_i \quad \text{" + t("avec", "subject to")
             + r"} \quad \sum_{i \in P} a_{ij}\,x_i = 1 \;\; \forall j, \qquad x_i \in \{0,1\}")
    st.caption(t("x_i = 1 si la tournée i est choisie ; l_i = sa longueur ; a_ij = 1 si la tournée i contient la "
                 "commande j. Chaque commande doit être dans exactement une tournée choisie.",
                 "x_i = 1 if tour i is chosen; l_i = its length; a_ij = 1 if tour i contains order j. Each order "
                 "must be in exactly one chosen tour."))
    st.markdown(t("""
**Pourquoi elle n’est jamais moins bonne que le tabou.** Les tournées de la meilleure solution du tabou font
partie de la mémoire : le solveur peut toujours les reprendre telles quelles, et ne propose autre chose que
s’il trouve plus court.

**Ce qu’elle coûte.** Du temps : le solveur est limité à 20 secondes par appel. Sur une grande journée, il
peut s’arrêter avant d’avoir prouvé qu’il a trouvé la meilleure combinaison ; la solution reste valide.

**Les réglages possibles** (dans « Réglages avancés ») : quelles tournées mémoriser, et à quel moment appeler
le solveur. Le réglage proposé par défaut convient dans la plupart des cas.
""", """
**Why it is never worse than tabu search.** The tours of the best tabu solution are part of the memory: the
solver can always take them back as they are, and only proposes something else if it finds a shorter one.

**What it costs.** Time: the solver is limited to 20 seconds per call. On a large day, it may stop before
proving that it has found the best combination; the solution is still valid.

**Possible settings** (in “Advanced settings”): which tours to remember, and when to call the solver. The
default setting suits most cases.
"""))
    link("simulate", t("L’essayer sur une journée", "Try it on a day"), ":material/play_circle:")


def _reading() -> None:
    st.markdown(t("#### Les indicateurs affichés", "#### The indicators shown"))
    st.markdown(t("""
| Indicateur | Ce qu’il mesure | Comment le lire |
|---|---|---|
| **Distance totale** | La somme des longueurs de toutes les tournées | Plus c’est petit, mieux c’est : c’est le critère qui désigne la meilleure méthode |
| **Gain du regroupement** | La marche évitée par rapport à une tournée par commande | 60 % = le préparateur marche 60 % de moins que s’il préparait chaque commande seule |
| **Écart au meilleur** | Dans une comparaison, la marche en plus par rapport à la meilleure méthode | 0 % = la meilleure ; 2 % = 2 % de marche en plus |
| **Nombre de tournées** | Combien de fois le préparateur part du dépôt | Dépend surtout de la capacité du chariot |
| **Temps de calcul** | Le temps pris par l’ordinateur | Compromis qualité / rapidité |
| **Solution vérifiée** | Chaque commande dans une seule tournée, capacité respectée | ✅ = solution valide |
""", """
| Indicator | What it measures | How to read it |
|---|---|---|
| **Total distance** | The sum of the lengths of all the tours | The smaller, the better: this is the criterion that picks the best method |
| **Batching saving** | The walking avoided compared with one tour per order | 60% = the picker walks 60% less than when picking each order alone |
| **Gap to best** | In a comparison, the extra walking compared with the best method | 0% = the best; 2% = 2% more walking |
| **Number of tours** | How many times the picker leaves the depot | Depends mainly on the cart capacity |
| **Computing time** | The time taken by the computer | Quality / speed trade-off |
| **Verified** | Each order in exactly one tour, capacity respected | ✅ = valid solution |
"""))
    if is_en():
        st.latex(r"\text{Batching saving} = 100 \times \frac{d_{\text{one tour per order}} - d_{\text{method}}}"
                 r"{d_{\text{one tour per order}}}")
        st.latex(r"\text{Gap to best} = 100 \times \frac{d_{\text{method}} - d_{\text{best}}}{d_{\text{best}}}")
    else:
        st.latex(r"\text{Gain du regroupement} = 100 \times \frac{d_{\text{une tournée par commande}} - d_{\text{méthode}}}"
                 r"{d_{\text{une tournée par commande}}}")
        st.latex(r"\text{Écart au meilleur} = 100 \times \frac{d_{\text{méthode}} - d_{\text{meilleure}}}{d_{\text{meilleure}}}")
    st.markdown(t("""
**Courbe de convergence.** Elle montre la meilleure distance trouvée au fil du temps : une courbe qui
descend vite puis s’aplatit signifie que la méthode a trouvé l’essentiel du gain rapidement.

**Comparer équitablement.** Une comparaison n’a de sens que sur les **mêmes commandes** : c’est ce que fait la
page « Comparer des scénarios ». Pour savoir si une méthode est vraiment meilleure, répétez l’essai sur
plusieurs journées (changez le numéro de tirage dans « Personnalisé ») : un écart qui se répète est plus
fiable qu’un écart observé une seule fois.
""", """
**Convergence curve.** It shows the best distance found over time: a curve that drops quickly then flattens
means that the method found most of the gain early.

**Comparing fairly.** A comparison only makes sense on the **same orders**: this is what the “Compare” page
does. To know whether a method is really better, repeat the test on several days (change the draw number in
“Custom”): a gap that repeats is more reliable than a gap seen only once.
"""))


def _protocol() -> None:
    st.markdown(t("""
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
""", """
#### What the model assumes
1. **One picker, one cart**: each tour starts and ends at the depot, without exceeding the capacity.
2. **Capacity in number of items**: weight and volume are not taken into account.
3. **Distances only**: the time to take items off the shelf and waiting time are not counted.
4. **No congestion**: several pickers do not get in each other’s way in the aisles.
5. **Orders known in advance**: all the orders of the day are available at the start.

#### How the results are guaranteed
- Every solution is **checked**: each order is in exactly one tour and no cart overflows.
- Distances are **recomputed** independently of the method that produced the solution.
- The same random seed **always gives the same result**: a calculation can be redone identically.

#### Limits to keep in mind
- The generated orders follow simple rules (5 to 25 items, uniform or class-based demand): for a real decision,
  import your own orders.
- Computing times depend on the computer; they are longer on the online server.
- The exact model is only offered on small days, because its computing time explodes with size.
"""))


GLOSSARY_FR = {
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
    "UL (unité de longueur)": "Unité de distance des calculs : la largeur d’un emplacement de stockage. Convertie en "
                              "mètres à l’affichage.",
    "C&W(ii)": "Heuristique d’économies de Clarke et Wright : regroupe d’abord les commandes qui partagent le plus "
               "de chemin.",
    "Gain du regroupement": "Marche évitée en regroupant les commandes, par rapport à une tournée par commande.",
    "Graine aléatoire": "Nombre qui fixe le hasard d’une méthode : même graine, même résultat.",
}
GLOSSARY_EN = {
    "Order": "List of items requested by a customer (here 5 to 25 items).",
    "Tour (batch)": "Group of orders picked in a single trip with the cart.",
    "Cart capacity": "Maximum number of items per tour.",
    "Depot": "Start and end point of every tour.",
    "Routing rule": "How the picker moves through the aisles (S-shape, largest gap).",
    "Heuristic": "Fast calculation rule that gives a good solution, without a guarantee of optimality.",
    "Metaheuristic": "General exploration strategy that improves a solution step by step (tabu, ILS, ABHC).",
    "Matheuristic": "Combination of a metaheuristic and a mathematical optimisation model.",
    "Local optimum": "Solution that no small change improves, without necessarily being the best.",
    "Solver": "Software that solves a mathematical model (here HiGHS).",
    "LU (length unit)": "Distance unit of the calculations: the width of one storage location. Converted into "
                        "metres on screen.",
    "C&W(ii)": "Clarke and Wright savings heuristic: first groups the orders that share the most of their path.",
    "Batching saving": "Walking avoided by batching the orders, compared with one tour per order.",
    "Random seed": "Number that fixes the randomness of a method: same seed, same result.",
}


def _glossary() -> None:
    terms = GLOSSARY_EN if is_en() else GLOSSARY_FR
    st.markdown(t("#### Glossaire", "#### Glossary"))
    q = st.text_input(t("Chercher un terme", "Search for a term"), key="g_q",
                      placeholder=t("Par exemple : tournée, solveur…", "For example: tour, solver…"))
    shown = {term: d for term, d in terms.items() if not q or q.lower() in (term + " " + d).lower()}
    if not shown:
        st.caption(t("Aucun terme ne correspond. Essayez un mot plus court.", "No term matches. Try a shorter word."))
    for term, d in shown.items():
        st.markdown(f"**{term}**  \n{d}")


CHAPTERS = {"Le problème": (_problem, "The problem"),
            "L’entrepôt et les parcours": (_warehouse, "Warehouse and routing"),
            "Les méthodes": (_methods, "The methods"),
            "La matheuristique": (_matheuristic, "The matheuristic"),
            "Lire les résultats": (_reading, "Reading the results"),
            "Hypothèses et limites": (_protocol, "Assumptions and limits"),
            "Glossaire": (_glossary, "Glossary")}
NAMES = list(CHAPTERS)


def _title(c: str) -> str:
    return t(c, CHAPTERS[c][1])


def _goto(i: int) -> None:
    st.session_state["guide_ch"] = NAMES[i]


def render() -> None:
    page_header(t("Guide méthodologique", "Guide"),
                t("Tout ce qu’il faut pour utiliser l’application et comprendre les résultats, sans prérequis. "
                  "Sept chapitres courts, à lire dans l’ordre ou séparément.",
                  "Everything you need to use the app and understand the results, with no prerequisites. Seven "
                  "short chapters, to read in order or separately."))
    nav, body = st.columns([1, 3.4], gap="large")
    with nav:
        ch = st.radio(t("Chapitres", "Chapters"), NAMES, key="guide_ch",
                      format_func=lambda c: f"{NAMES.index(c) + 1}. {_title(c)}")
    i = NAMES.index(ch)
    with body:
        CHAPTERS[ch][0]()
        st.write("")
        st.divider()
        c1, c2 = st.columns(2)
        if i > 0:
            c1.button(t(f"Précédent : {_title(NAMES[i - 1])}", f"Previous: {_title(NAMES[i - 1])}"),
                      icon=":material/arrow_back:", on_click=_goto, args=(i - 1,), key="g_prev")
        if i < len(NAMES) - 1:
            with c2:
                st.button(t(f"Suivant : {_title(NAMES[i + 1])}", f"Next: {_title(NAMES[i + 1])}"),
                          icon=":material/arrow_forward:", on_click=_goto, args=(i + 1,), key="g_next", type="primary")
        else:
            with c2:
                link("simulate", t("Passer à la pratique : simuler un scénario", "Put it into practice: simulate a scenario"),
                     ":material/play_circle:")
    footer()
