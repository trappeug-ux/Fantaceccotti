"""
Test di verifica sulla Fantagiornata 9a: Mainagionni FC vs AS Trippy
"""
from rules import PlayerPerformance, TeamLineup, calculate_match


def run_test():
    home = TeamLineup(
        name="Mainagionni FC",
        starters=[
            PlayerPerformance("Svilar", "P", voto=6.0),
            PlayerPerformance("Akanji", "D", voto=6.0),
            PlayerPerformance("Oyono", "D", voto=7.0),
            PlayerPerformance("Provstgaard", "D", voto=7.0, gol_fatti=1),
            PlayerPerformance("Leite", "D", voto=None),
            PlayerPerformance("Kone", "C", voto=6.0, assist=1),
            PlayerPerformance("Rovella", "C", voto=6.0),
            PlayerPerformance("Kessie", "C", voto=6.0, rigori_sbagliati=1),
            PlayerPerformance("De Ketelaere", "A", voto=5.5),
            PlayerPerformance("Esposito", "A", voto=6.0),
            PlayerPerformance("Lang", "A", voto=7.0),
        ],
        bench=[
            PlayerPerformance("Neres", "A", voto=6.5, ammonito=True),
            PlayerPerformance("Cancellieri", "A", sv=True),
            PlayerPerformance("Ederson", "C", sv=True),
            PlayerPerformance("Coulibaly", "C", voto=6.0),
            PlayerPerformance("Kaiki", "D", voto=6.0),
            PlayerPerformance("Lucumi", "D", voto=5.0),
            PlayerPerformance("Gollini", "P", voto=None),
        ],
    )

    away_6uff = TeamLineup(
        name="AS Trippy",
        starters=[
            PlayerPerformance("Butez", "P", voto=6.5),
            PlayerPerformance("Hermoso", "D", voto=8.0),
            PlayerPerformance("Palma", "D", voto=None),
            PlayerPerformance("Pavlovic", "D", voto=None),
            PlayerPerformance("Theate", "D", voto=6.5),
            PlayerPerformance("Cristante", "C", voto=6.0),
            PlayerPerformance("Da Cunha", "C", voto=7.0, ammonito=True),
            PlayerPerformance("Rabiot", "C", voto=6.0),
            PlayerPerformance("Moreira", "C", voto=6.0),
            PlayerPerformance("Ghedjemis", "A", voto=6.5),
            PlayerPerformance("Thuram", "A", voto=8.0, gol_fatti=2),
        ],
        bench=[
            PlayerPerformance("Sanchez", "P", voto=None),
            PlayerPerformance("Coco", "D", voto=5.0, ammonito=True),
            PlayerPerformance("Rrahmani", "D", voto=6.0),
            PlayerPerformance("Vlasic", "C", voto=6.0),
            PlayerPerformance("Pobega", "C", voto=5.5),
            PlayerPerformance("Cambiaghi", "A", voto=5.5),
            PlayerPerformance("Njie", "A", voto=4.5),
        ],
    )

    res1 = calculate_match(home, away_6uff)
    print(f"[6 d'ufficio] {res1['home_name']} {res1['goals_home']}-{res1['goals_away']} {res1['away_name']} "
          f"({res1['home']['totale']} vs {res1['away']['totale']})")
    assert res1["home"]["totale"] == 69.5
    assert res1["away"]["totale"] == 75.5
    assert (res1["goals_home"], res1["goals_away"]) == (1, 2)

    # Test Live: Rabiot gol, Moreira ammonito
    away_6uff.starters[7].gol_fatti = 1
    away_6uff.starters[8].ammonito = True
    res2 = calculate_match(home, away_6uff)
    print(f"[Live Milan]  {res2['home_name']} {res2['goals_home']}-{res2['goals_away']} {res2['away_name']} "
          f"({res2['home']['totale']} vs {res2['away']['totale']})")
    assert res2["home"]["totale"] == 69.5
    assert res2["away"]["totale"] == 78.0
    assert (res2["goals_home"], res2["goals_away"]) == (1, 3)
    print("Tutti i test superati con successo!")


if __name__ == "__main__":
    run_test()
