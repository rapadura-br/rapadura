# Identidade visual da Rapadura

![Rapadura é doce, mas não dá mole.](banner.svg)

## GitHub

Use [avatar.png](avatar.png) no perfil da organização. O fundo creme e a margem preservam o desenho no recorte circular.

Para exibir o banner no README da raiz, cole a linha abaixo logo depois do título.

```md
![Rapadura é doce, mas não dá mole.](assets/brand/banner.svg)
```

Para exibir só a marca horizontal conforme o tema do leitor, use este trecho no README da raiz.

```html
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/brand/horizontal-escuro.svg">
  <img src="assets/brand/horizontal-claro.svg" width="360" alt="Rapadura">
</picture>
```

## Arquivos

Cada desenho tem um SVG editável e uma exportação PNG. Os SVGs funcionam sem fontes externas. Os nomes claro e escuro indicam a cor do fundo onde a marca será exibida.

| Arquivo | Uso |
| --- | --- |
| [logo.svg](logo.svg) | Símbolo principal com fundo transparente |
| [mascote.svg](mascote.svg) | Ilustração transparente para documentação e comunidade |
| [horizontal-claro.svg](horizontal-claro.svg) | Nome verde para fundos claros |
| [horizontal-escuro.svg](horizontal-escuro.svg) | Nome creme para fundos escuros |
| [banner.svg](banner.svg) | Capa de 1600 × 480 com o mascote |
| [avatar.svg](avatar.svg) | Matriz do avatar de 512 × 512 |
| [favicon.svg](favicon.svg) | Símbolo simplificado para abas do navegador |

## Site

Se o serviço web publicar a pasta public na raiz do domínio, copie os ícones a partir da raiz do repositório.

```sh
mkdir -p services/web/public
cp assets/brand/favicon.{svg,ico,png} services/web/public/
```

Em shells sem expansão de chaves, copie os três arquivos individualmente. O ICO contém 16, 32 e 48 px. O PNG tem 32 px.

```html
<link rel="icon" href="/favicon.ico" sizes="16x16 32x32 48x48">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
```

## Paleta e tipografia

Verde profundo `#103D2B`, verde da lupa `#20754C`, caramelo `#D47323`, marrom `#91451C`, dourado `#FFBD48` e creme `#FFF5E1`. O nome usa Poppins Bold com ajuste de peso e espaçamento, convertido em curvas. Preserve as proporções ao redimensionar.
