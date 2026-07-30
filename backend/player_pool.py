"""
Supplemental player universe.
==============================

A broad, realistic draft board so the pick dropdown covers essentially every
fantasy-relevant player — not just the handful the demo narrative needs.

Entries are ``(name, position, team, adp, is_rookie)``. ADPs are approximate
2026 best-ball values (overlaps with the curated demo pool are fine — the engine
only uses the number). The ``seed_demo`` loader:

    * skips any name already present in the curated demo pool / draft board
      (matched case-insensitively), so the demo anchors keep their tuned values;
    * derives ``early_season_target_share`` for WR/TE from ADP.

This is intentionally a static, offline board (no live ADP feed) so the desktop
app works with zero external dependencies.
"""

from __future__ import annotations

# (name, position, team, adp, is_rookie)
SUPPLEMENTAL_PLAYERS: list[tuple[str, str, str, float, bool]] = [
    # --- elite tier the demo pool was missing ---------------------------- #
    ("Ja'Marr Chase", "WR", "CIN", 1, False),
    ("Justin Jefferson", "WR", "MIN", 3, False),
    ("CeeDee Lamb", "WR", "DAL", 4, False),
    ("Jahmyr Gibbs", "RB", "DET", 5, False),
    ("Brian Thomas Jr.", "WR", "JAX", 11, False),
    ("De'Von Achane", "RB", "MIA", 13, False),
    ("Ashton Jeanty", "RB", "LV", 14, False),
    ("Derrick Henry", "RB", "BAL", 17, False),
    ("Brock Bowers", "TE", "LV", 19, False),
    ("Nico Iamaleava", "QB", "TEN", 210, True),
    # --- RB ------------------------------------------------------------- #
    ("Bucky Irving", "RB", "TB", 21, False),
    ("Chase Brown", "RB", "CIN", 26, False),
    ("James Conner", "RB", "ARI", 34, False),
    ("Alvin Kamara", "RB", "NO", 38, False),
    ("Joe Mixon", "RB", "HOU", 41, False),
    ("David Montgomery", "RB", "DET", 48, False),
    ("Isiah Pacheco", "RB", "KC", 52, False),
    ("D'Andre Swift", "RB", "CHI", 58, False),
    ("Brian Robinson Jr.", "RB", "WAS", 64, False),
    ("Javonte Williams", "RB", "DAL", 66, False),
    ("Zach Charbonnet", "RB", "SEA", 69, False),
    ("Jaylen Warren", "RB", "PIT", 74, False),
    ("Rachaad White", "RB", "TB", 77, False),
    ("Jordan Mason", "RB", "MIN", 82, False),
    ("Tyjae Spears", "RB", "TEN", 91, False),
    ("Trey Benson", "RB", "ARI", 96, False),
    ("Blake Corum", "RB", "LAR", 104, False),
    ("Nick Chubb", "RB", "HOU", 108, False),
    ("Travis Etienne Jr.", "RB", "JAX", 112, False),
    ("Rico Dowdle", "RB", "CAR", 118, False),
    ("Tank Bigsby", "RB", "JAX", 124, False),
    ("Jaydon Blue", "RB", "DAL", 138, True),
    ("Kaleb Johnson", "RB", "PIT", 142, True),
    ("Braelon Allen", "RB", "NYJ", 150, False),
    ("Tyrone Tracy Jr.", "RB", "NYG", 156, False),
    ("Roschon Johnson", "RB", "CHI", 168, False),
    # --- WR ------------------------------------------------------------- #
    ("Davante Adams", "WR", "LAR", 28, False),
    ("Mike Evans", "WR", "TB", 31, False),
    ("Chris Godwin", "WR", "TB", 39, False),
    ("Cooper Kupp", "WR", "SEA", 43, False),
    ("Zay Flowers", "WR", "BAL", 46, False),
    ("Xavier Worthy", "WR", "KC", 49, False),
    ("Jordan Addison", "WR", "MIN", 53, False),
    ("Jameson Williams", "WR", "DET", 56, False),
    ("George Pickens", "WR", "DAL", 59, False),
    ("Tee Higgins", "WR", "CIN", 33, False),
    ("Jaxon Smith-Njigba", "WR", "SEA", 37, False),
    ("Jauan Jennings", "WR", "SF", 61, False),
    ("Rashee Rice", "WR", "KC", 47, False),
    ("DeAndre Hopkins", "WR", "BAL", 98, False),
    ("Keon Coleman", "WR", "BUF", 84, False),
    ("Jayden Reed", "WR", "GB", 76, False),
    ("Stefon Diggs", "WR", "NE", 92, False),
    ("Christian Kirk", "WR", "HOU", 114, False),
    ("Courtland Sutton", "WR", "DEN", 63, False),
    ("Michael Pittman Jr.", "WR", "IND", 71, False),
    ("Adonai Mitchell", "WR", "IND", 132, False),
    ("Xavier Legette", "WR", "CAR", 121, False),
    ("Marvin Mims Jr.", "WR", "DEN", 116, False),
    ("Wan'Dale Robinson", "WR", "NYG", 128, False),
    ("Darnell Mooney", "WR", "ATL", 94, False),
    ("Romeo Doubs", "WR", "GB", 134, False),
    ("Jalen McMillan", "WR", "TB", 136, False),
    ("Emeka Egbuka", "WR", "TB", 78, True),
    ("Matthew Golden", "WR", "GB", 86, True),
    ("Travis Hunter", "WR", "JAX", 54, True),
    ("Jayden Higgins", "WR", "HOU", 126, True),
    ("Tre Harris", "WR", "LAC", 144, True),
    ("Jack Bech", "WR", "LV", 158, True),
    ("Khalil Shakir", "WR", "BUF", 101, False),
    ("Cedric Tillman", "WR", "CLE", 146, False),
    ("Jordan Whittington", "WR", "LAR", 172, False),
    ("Quentin Johnston", "WR", "LAC", 148, False),
    ("Ricky Pearsall", "WR", "SF", 122, False),
    # --- TE ------------------------------------------------------------- #
    ("T.J. Hockenson", "TE", "MIN", 67, False),
    ("Kyle Pitts", "TE", "ATL", 89, False),
    ("Evan Engram", "TE", "DEN", 83, False),
    ("Jake Ferguson", "TE", "DAL", 106, False),
    ("Tucker Kraft", "TE", "GB", 97, False),
    ("Colston Loveland", "TE", "CHI", 111, True),
    ("Tyler Warren", "TE", "IND", 109, True),
    ("Pat Freiermuth", "TE", "PIT", 133, False),
    ("Hunter Henry", "TE", "NE", 141, False),
    ("Isaiah Likely", "TE", "BAL", 137, False),
    ("Cole Kmet", "TE", "CHI", 152, False),
    ("Cade Otton", "TE", "TB", 154, False),
    ("Zach Ertz", "TE", "WAS", 160, False),
    ("Mark Andrews", "TE", "BAL", 75, False),
    ("Dalton Kincaid", "TE", "BUF", 88, False),
    # --- QB ------------------------------------------------------------- #
    ("Lamar Jackson", "QB", "BAL", 42, False),
    ("Joe Burrow", "QB", "CIN", 57, False),
    ("Kyler Murray", "QB", "ARI", 79, False),
    ("Justin Herbert", "QB", "LAC", 93, False),
    ("Brock Purdy", "QB", "SF", 99, False),
    ("Caleb Williams", "QB", "CHI", 87, False),
    ("Dak Prescott", "QB", "DAL", 102, False),
    ("Jared Goff", "QB", "DET", 110, False),
    ("Bo Nix", "QB", "DEN", 103, False),
    ("C.J. Stroud", "QB", "HOU", 81, False),
    ("Drake Maye", "QB", "NE", 117, False),
    ("Trevor Lawrence", "QB", "JAX", 129, False),
    ("Justin Fields", "QB", "NYJ", 131, False),
    ("Anthony Richardson", "QB", "IND", 139, False),
    ("Michael Penix Jr.", "QB", "ATL", 143, False),
    ("J.J. McCarthy", "QB", "MIN", 135, False),
]
