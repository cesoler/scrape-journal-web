// Execute com o servidor Python ativo: npm run test:ui
import assert from 'node:assert/strict'
import { mkdir, writeFile } from 'node:fs/promises'
import { chromium } from 'playwright'
import AxeBuilder from '@axe-core/playwright'
const baseURL = process.env.TEST_BASE_URL ?? 'http://127.0.0.1:3000'
const browser = await chromium.launch()
const output = 'evaluation/verificacao-ui'
await mkdir(output, { recursive: true })
const report = { baseURL, executedAt: new Date().toISOString(), checks: [], accessibility: [] }
try {
  for (const viewport of [{ width: 1440, height: 1050 }, { width: 390, height: 844 }]) {
    const context = await browser.newContext({ viewport, colorScheme: 'light' })
    const page = await context.newPage()
    const errors = []
    page.on('pageerror', (e) => errors.push(e.message))
    await page.goto(baseURL)
    assert.equal(await page.getByRole('heading', { level: 1 }).innerText(), 'Scrape Journal')
    assert.equal(await page.getByText('Modo demonstração:', { exact: false }).count(), 0)
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true)
    const result = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa']).analyze()
    report.accessibility.push({ viewport, violations: result.violations.map(({ id, impact, nodes }) => ({ id, impact, targets: nodes.map(n => n.target) })) })
    assert.equal(result.violations.length, 0, JSON.stringify(report.accessibility))
    await page.screenshot({ path: `${output}/inicio-${viewport.width}.png`, fullPage: true })
    await page.getByLabel('Sua pergunta').fill('João Hilbert Gucci')
    const response = page.waitForResponse(r => r.url().endsWith('/api/ask'))
    await page.getByRole('button', { name: 'Consultar', exact: true }).click()
    const res = await response
    if (res.status() === 503) {
      await page.getByText('Não foi possível gerar a resposta.', { exact: true }).waitFor()
    } else {
      assert.equal(res.status(), 200)
      await page.getByRole('heading', { name: 'Resposta', exact: true }).waitFor()
    }
    await page.getByRole('heading', { name: /Notícias recuperadas/ }).waitFor()
    assert.ok(await page.getByRole('link', { name: 'Abrir notícia ↗' }).count() > 0)
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true)
    await page.screenshot({ path: `${output}/consulta-real-${viewport.width}.png`, fullPage: true })
    assert.deepEqual(errors, [])
    report.checks.push({ viewport, realApiStatus: res.status(), overflow: false, javascriptErrors: errors })
    // Fixtures de contrato verificam os estados da interface; não são evidências de geração real.
    const source = { ref:'N1',news_id:'1202',title:'João Hilbert estreia nas passarelas internacionais',excerpt:'Modelo desfilou para a Gucci durante a Semana de Moda de Milão',category:'entretenimento',url:'https://gshow.globo.com',published_at:'2026-09-25',score:0.3,cited:true }
    for (const status of ['answered','insufficient','no_results']) {
      await page.route('**/api/ask', r => r.fulfill({ status:200,contentType:'application/json',body:JSON.stringify({status,answer:status==='no_results'?'Não encontrei notícias.':'Resposta de teste [N1].',sources:status==='no_results'?[]:[source]}) }))
      await page.getByLabel('Sua pergunta').fill(`Teste ${status}`)
      await page.getByRole('button', { name:'Consultar',exact:true }).click()
      await page.getByRole('heading',{name:'Resposta',exact:true}).waitFor()
      if (status==='answered') {
        await page.getByRole('link',{name:'N1',exact:true}).click()
        assert.equal(new URL(page.url()).hash,'#fonte-N1')
      }
      await page.unroute('**/api/ask')
    }
    report.checks.at(-1).fixtureStates=['answered','insufficient','no_results']
    await context.close()
  }
} finally {
  await writeFile(`${output}/relatorio.json`, JSON.stringify(report,null,2)+'\n')
  await browser.close()
}
console.log(JSON.stringify(report,null,2))
