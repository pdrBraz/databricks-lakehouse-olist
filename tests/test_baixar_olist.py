import io
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import baixar_olist as b


def criar_zip(nomes):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for nome in nomes:
            z.writestr(nome, "id,texto\n1,a\n")
    buf.seek(0)
    return buf


class TestBaixarOlist(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def test_extrai_so_os_esperados(self):
        b.extrair(criar_zip([*b.ARQUIVOS, "../intruso.csv"]), self.dir / "data")
        self.assertEqual({p.name for p in (self.dir / "data").iterdir()}, set(b.ARQUIVOS))
        self.assertFalse((self.dir / "intruso.csv").exists())
        self.assertTrue(b.conferir(self.dir / "data"))

    def test_zip_incompleto_falha(self):
        with self.assertRaises(ValueError):
            b.extrair(criar_zip(b.ARQUIVOS[:-1]), self.dir)

    def test_arquivo_ausente_reprova(self):
        self.assertFalse(b.conferir(self.dir))

    def test_quebra_de_linha_no_campo_conta_um_registro(self):
        arq = self.dir / "r.csv"
        arq.write_bytes(b'id,texto\r\n1,"linha 1\r\nlinha 2"\r\n2,ok\r\n')
        self.assertEqual(b.contar(arq), (2, 3))


if __name__ == "__main__":
    unittest.main()
