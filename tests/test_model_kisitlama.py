from toplayici.model import Ilan, ISKUR


def test_kisitlama_varsayilan_bos_ve_dicte_tasinir():
    i = Ilan(kaynak=ISKUR, kaynak_id="1", kurum="K", baslik="B", link="https://a/")
    assert i.kisitlama == ""
    j = Ilan(kaynak=ISKUR, kaynak_id="1", kurum="K", baslik="B", link="https://a/",
             kisitlama="engelli")
    assert Ilan.from_dict(j.to_dict()).kisitlama == "engelli"
