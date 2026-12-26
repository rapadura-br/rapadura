import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { apiTest, expect } from '../support/merged-fixtures.ts';
import { pointTo, publishSample } from '../support/publication-samples.ts';

/** Packages written by the Python library, loaded by the real command and read over HTTP. */
const test = apiTest.extend<{ storage: string }>({
  // biome-ignore lint/correctness/noEmptyPattern: Playwright requires the destructuring pattern.
  storage: async ({}, use) => {
    const root = await mkdtemp(join(tmpdir(), 'rapadura-site-'));
    await use(root);
    await rm(root, { recursive: true, force: true });
  },
});

/** Text of a page without tags and entities React adds between values. */
const textOf = (html: string): string =>
  html
    .replace(/<script[\s\S]*?<\/script>/g, '')
    .replace(/<[^>]*>/g, ' ')
    .replace(/&nbsp;|\u00a0/g, ' ')
    .replace(/\s+/g, ' ');

test.describe('Published profile', () => {
  test('[P0] shows the mandate and each citation, without borrowing from a homonym', async ({
    request,
    site,
    storage,
  }) => {
    await publishSample(storage, 'first');
    await site.loadPublication(storage);

    const html = await (await request.get('/politicos/camara:101')).text();
    const text = textOf(html);
    expect(text).toContain('Ana Exemplo');
    expect(text).toContain('Partido informado pela Câmara: AAA');
    expect(text).toContain('UF informada pela Câmara: SP');
    expect(text).toContain('Data do documento 03/02/2026');
    expect(text).toContain('Valor do documento -R$ 1.234.567,89');
    expect(text).toContain('Fornecedor Papelaria Exemplo');
    expect(text).toContain('não verificado');
    expect(text).toContain('ceap_invalid_supplier_document , versão 1');
    expect(html).toContain('href="https://www.camara.leg.br/cota-parlamentar/documentos/publ/1/2026/1.pdf"');

    const homonym = await (await request.get('/politicos/camara:102')).text();
    expect(textOf(homonym)).toContain('Fornecedor pessoa física');
    expect(textOf(homonym)).toContain('Valor do documento R$ 0,00');
    expect(textOf(homonym)).not.toContain('Partido informado');
    expect(homonym).not.toMatch(/Papelaria|1\.pdf/);

    const clean = await (await request.get('/politicos/camara:103')).text();
    expect(textOf(clean)).toContain('Nenhum Indício nas Regras atuais');
  });

  test('[P0] keeps hostile and private values out of the page and the logs', async ({ request, site, storage }) => {
    await publishSample(storage, 'unsafe');
    const output = await site.loadPublication(storage);
    const html = await (await request.get('/politicos/camara:101')).text();
    expect(textOf(html)).toContain('Regra ceap_invalid_supplier_document');
    // The hydration data is part of the page too.
    for (const written of [html, output, site.logs()]) {
      expect(written).not.toMatch(/sentinel|evil\.test|000\.000\.001/);
      expect(written).not.toContain('<script>alert(1)');
    }
    expect(html).toContain('&lt;script&gt;alert(1)&lt;/script&gt;');
  });

  test('[P0] never mixes two publications while they switch', async ({ request, site, storage }) => {
    const second = await publishSample(storage, 'second');
    const first = await publishSample(storage, 'first');
    await site.loadPublication(storage);

    let switching = true;
    const seen = new Set<string>();
    const read = async () => {
      while (switching) {
        const response = await request.get('/politicos/camara:101');
        expect(response.status()).toBe(200);
        const text = textOf(await response.text());
        const party = /Partido informado pela Câmara: (\w+)/.exec(text)?.[1];
        const version = /, versão (\d)/.exec(text)?.[1];
        seen.add(`${party} ${version}`);
      }
    };
    const readers = Promise.all([read(), read(), read(), read()]);
    try {
      for (const runId of [second, first, second, first]) {
        await pointTo(storage, runId);
        await site.loadPublication(storage);
      }
    } finally {
      switching = false;
      await readers;
    }
    expect([...seen].sort()).toEqual(['AAA 1', 'CCC 2']);
  });
});
