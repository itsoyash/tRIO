const {test} = require('node:test')
const assert = require('node:assert/strict')
const {chromium} = require('playwright')
const {pathToFileURL} = require('node:url')

async function shop(t) {
  const browser = await chromium.launch({executablePath:process.env.CHROME_PATH})
  t.after(() => browser.close())
  const page = await browser.newPage()
  page.setDefaultTimeout(5000)
  await page.goto(pathToFileURL(require.resolve('../outputs/Pasal Sathi.html')).href)
  await page.evaluate(() => {
    db.items = [{id:1,name:'Rice',np:'चामल',sku:'A',unit:'kg',stock:3,price:90,shelf:'S'}]
    openPico()
  })
  return page
}

test('Pico matches complete SKUs and confirms spoken Nepali quantities', async t => {
  const page = await shop(t)
  assert.deepEqual(await page.evaluate(() => {
    ask('dudh ko bhau kati ho?')
    return db.recent
  }), [])
  assert.deepEqual(await page.evaluate(() => {ask('A'); return db.recent}), [1])
  for (const [command,approve,expected] of [
    ['चामल दुई थप',false,3], ['चामल दुई थप',true,5],
    ['चामल तीनवटा घटाउ',true,2], ['चामल २ थप',true,4]
  ]) {
    page.once('dialog', d => approve ? d.accept() : d.dismiss())
    assert.equal(await page.evaluate(q => {ask(q);return get(1).stock},command), expected)
  }
})
