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

test('sales and unmet demand protect units in forms and imports', async t => {
  const page = await shop(t)
  assert.equal(await page.evaluate(() => {
    const rice = get(1)
    if (unitChangeError(rice,'packet')) return false
    db.requests.push({id:1,time:Date.now(),qty:2})
    if (!unitChangeError(rice,'packet') || unitChangeError(rice,'kg')) return false
    db.requests = []
    db.bills.push({time:Date.now(),lines:[{...rice,qty:2}]})
    edit(1)
    $('item').elements.unit.value = 'packet'
    $('item').requestSubmit()
    return Boolean($('itemFeedback')?.textContent.includes('history'))
  }),true)
  await page.evaluate(() => {$('modal').close();importForm()})
  await page.locator('#file').setInputFiles({
    name:'stock.csv', mimeType:'text/csv',
    buffer:Buffer.from('Item,Nepali,Price NPR,Stock,Unit,Shelf\nRice,चामल,90,10,packet,S')
  })
  await page.locator('#preview').filter({hasText:'history'}).waitFor()
  assert.deepEqual(await page.evaluate(() => [get(1).unit,get(1).stock,!!$('apply')]),['kg',3,false])
})
