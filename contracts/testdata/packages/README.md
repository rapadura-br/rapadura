# contracts/testdata/packages

Pacotes-exemplo compartilhados pelas bibliotecas de protocolo Python e TypeScript (AD-15, R-003, P0-001). As duas linguagens leem os mesmos pacotes e precisam resolver o mesmo run.

Casos que o E01 vai adicionar, um diretório por caso:

- `valid/`: `_LATEST` aponta para um run com manifesto válido.
- `run-without-manifest/`: um run sem `_manifest.json`, que precisa ser ignorado.
- `failed-before-latest/`: run novo sem `_LATEST` atualizado; o leitor mantém o anterior.
- `bad-hash/`: hash do arquivo diverge do manifesto; o pacote é recusado.
