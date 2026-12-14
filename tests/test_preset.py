"""Prove dei preset."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import catena  # noqa: E402
import preset  # noqa: E402


def test_salva_apri_elenca_elimina(tmp_path):
    b = str(tmp_path)
    r = dict(catena.PREDEFINITE, restauro_attivo=True, dehiss_quantita=0.4, formato="flac24")
    assert preset.salva("Vinile anni '70", r, b) == "Vinile anni '70"
    preset.salva("club", dict(catena.PREDEFINITE, volume="scelto", lufs_scelto=-8.0), b)
    assert preset.elenco(b) == ["club", "Vinile anni '70"]
    assert preset.apri("Vinile anni '70", b) == r
    assert preset.esiste("club", b) and not preset.esiste("altro", b)
    assert preset.elimina("club", b) and preset.elenco(b) == ["Vinile anni '70"]
    assert preset.apri("club", b) is None


def test_nomi_e_file_rovinati(tmp_path):
    b = str(tmp_path)
    assert preset.nome_valido('  A/B: "test"?  ') == "AB test"
    assert preset.nome_valido("...") == ""
    try:
        preset.salva("///", {}, b)
        assert False
    except ValueError:
        pass
    with open(os.path.join(b, "rotto" + preset.ESTENSIONE), "w") as f:
        f.write("{non json")
    assert preset.apri("rotto", b) is None
    # sovrascrittura
    preset.salva("x", {"eq_quantita": 0.1}, b)
    preset.salva("x", {"eq_quantita": 0.9}, b)
    assert preset.apri("x", b) == {"eq_quantita": 0.9}
    assert not [f for f in os.listdir(b) if f.endswith(".tmp")]
