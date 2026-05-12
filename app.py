import marimo

__generated_with = "0.23.5"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo
    import pandas as pd

    return mo, pd


@app.cell
def _(pd):
    df_futterwert = pd.read_excel("data/futterwert_tabellen/MSEXCEL/DLG_FWT_WK_2025.xlsx")
    return (df_futterwert,)


@app.cell
def _(df_futterwert, mo, pd):
    C_METRIC = "Metrik"
    C_REQUIREMENT_MIN = "minimal Bedarf"
    C_REQUIREMENT_MAX = "maximal Bedarf"
    df_requirements_default = pd.DataFrame({
        C_METRIC: ["CP", "MEFAN1", "ADFOM", "CA", "P", "NA"],
        C_REQUIREMENT_MIN: [930, 72.2, 1440, 41, 28, 6],
        C_REQUIREMENT_MAX: [2000, 100., 2_000, 100, 50, 50]
    })
    ui_requirements = mo.ui.data_editor(df_requirements_default)
    mo.md(f"""
    # Nährstoffgrenzen festlegen:
    Die Minimalgrenze sollte gleich dem Bedarf des Tieres sein, die Maximalgrenze gleich dem maximal verkraftbaren Nährstoffmenge. Die Maximalbedarf kann man an den Bedarf annähern solange man bereit ist einen im Gegenzug einen höheren Preis zu tolerieren.

    > Je enger die Minimal- und Maximalgrenzen beieinander sind, desto teurer (aber dafür akkurater) wird die Mischung!

    Futtermitteldatenbank beinhaltet Informationen zu folgenden Nährstoffen ([Beschreibungen hier](https://www.dlg.org/fileadmin/downloads/Landwirtschaft/Tierhaltung/Futtermittel/Fachinfos/Rinder/Futterwerttabellen_fuer_Wiederkaeuer/DLG_Futterwerttabellen.pdf)):
    {", ".join(list(df_futterwert.columns)[10:])}
    {ui_requirements}
    """)
    return C_METRIC, C_REQUIREMENT_MAX, C_REQUIREMENT_MIN, ui_requirements


@app.cell
def _(C_METRIC, df_futterwert, mo, ui_requirements):
    C_PRICE = "Preis €/kg Frischmasse"
    C_DRY_MASS_CONTENT = "TMGEHALT"
    nutrient_selection = ui_requirements.value[C_METRIC].tolist()
    df_futtermittel = mo.ui.table(df_futterwert[["FUTTERMITTELBEZEICHNUNG", "KONSERVIERUNG", C_DRY_MASS_CONTENT] + nutrient_selection].dropna(subset=["FUTTERMITTELBEZEICHNUNG"]))
    mo.md(f"""
    # Futtermittel aus Datenbank hinzufügen:
    {df_futtermittel}
    """)
    return C_DRY_MASS_CONTENT, C_PRICE, df_futtermittel, nutrient_selection


@app.cell
def _():
    return


@app.cell
def _(C_PRICE, df_futtermittel, mo):
    C_MASS = "Frischmasse [kg]"
    _df = df_futtermittel.value
    _cols = _df.columns
    ui_ration_selection = mo.ui.data_editor(_df.assign(**{C_PRICE:1.0})[[C_PRICE] + list(_cols)])
    mo.md(f"""
    # Auswahl der Rationskomponenten:
    {ui_ration_selection}
    """)
    return C_MASS, ui_ration_selection


@app.cell
def _(
    C_DRY_MASS_CONTENT,
    C_PRICE,
    C_REQUIREMENT_MAX,
    C_REQUIREMENT_MIN,
    ui_ration_selection,
    ui_requirements,
):
    import ast
    from pyscipopt import Model, quicksum
    model = Model()
    model.setParam("limits/time", 20)

    df_opt_consts = ui_ration_selection.value.drop(columns=["FUTTERMITTELBEZEICHNUNG", "KONSERVIERUNG", C_DRY_MASS_CONTENT])
    df_price = ui_ration_selection.value[[C_PRICE]]
    df_dry_mass = ui_ration_selection.value[[C_DRY_MASS_CONTENT]]

    opt_consts = df_opt_consts.values.copy().astype(object)
    opt_price = df_dry_mass.values.copy()
    dry_mass = df_dry_mass.values.copy()

    # create variable coefficients for every row -> vector of variable objects
    opt_vars = df_dry_mass.values.copy().astype(object)
    for j in range(opt_vars.shape[0]):
        opt_vars[j, 0] = model.addVar(vtype='C', name=f"x_{j}", lb=0)
    
    opt_consts = (0.001 * opt_vars * dry_mass).T @ opt_consts
    for i in range(1, opt_consts.shape[1]): # 1 to skip price column
        # sum of col for total values
        print(f"sum({opt_consts[:,i]}) >= {ui_requirements.value[C_REQUIREMENT_MIN].iloc[i-1]}") # -1 to offset for price column
        model.addCons(quicksum(opt_consts[:,i]) >= ui_requirements.value[C_REQUIREMENT_MIN].iloc[i-1], name=f"cons_min_bedarf_{i}") # -1 to offset for price column
        print(f"sum({opt_consts[:,i]}) <= {ui_requirements.value[C_REQUIREMENT_MAX].iloc[i-1]}") # -1 to offset for price column
        model.addCons(quicksum(opt_consts[:,i]) <= ui_requirements.value[C_REQUIREMENT_MAX].iloc[i-1], name=f"cons_max_bedarf_{i}") # -1 to offset for price column
    model.setObjective(quicksum((opt_vars * opt_price)[:,0])) # price col is col 0
    model.optimize()
    sol = ast.literal_eval(str(model.getBestSol()))
    return (sol,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Preisoptimierte Rationszusammensetzung:
    """)
    return


@app.cell
def _(
    C_DRY_MASS_CONTENT,
    C_MASS,
    nutrient_selection,
    sol,
    ui_ration_selection,
):
    ration = ui_ration_selection.value.assign(**{C_MASS: sol.values()})
    for col in nutrient_selection:
        ration[col] = ration[col] * ration[C_MASS] * ration[C_DRY_MASS_CONTENT] * 0.001
    ration[[C_MASS, "FUTTERMITTELBEZEICHNUNG", "KONSERVIERUNG", C_DRY_MASS_CONTENT] + nutrient_selection].set_index(["FUTTERMITTELBEZEICHNUNG", "KONSERVIERUNG"])
    return (ration,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Rationsnährwerte:
    """)
    return


@app.cell
def _(
    C_MASS,
    C_METRIC,
    C_PRICE,
    C_REQUIREMENT_MAX,
    C_REQUIREMENT_MIN,
    nutrient_selection,
    ration,
    ui_requirements,
):
    C_RATION = "Ration"
    ration_sum = ration[[C_MASS, C_PRICE] + nutrient_selection].sum().reset_index().rename(columns={0: "Ration", "index": C_METRIC})
    ration_sum[C_RATION] = ration_sum[C_RATION].round()
    df_ration_comp = ration_sum.merge(ui_requirements.value, on=C_METRIC).set_index(C_METRIC)[[C_REQUIREMENT_MIN, C_RATION, C_REQUIREMENT_MAX]]
    df_ration_comp
    return


if __name__ == "__main__":
    app.run()
