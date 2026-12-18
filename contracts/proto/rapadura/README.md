# proto/rapadura

Um diretório por dataset em `<dataset>/v<major>/`, com o package proto `rapadura.<dataset>.v<major>` (AD-14). O E01 cria `package/v1/manifest.proto` e `collections_ceap/v1/`.

Regras fixas: sem `Timestamp`, `Any`, `map` ou `oneof`; dinheiro em `int64` centavos; enum vira utf8 com o nome do valor.
