const {test} = require('node:test')
const assert = require('node:assert/strict')
const {chromium} = require('playwright')
const {pathToFileURL} = require('node:url')

async function shop(t) {
  const browser = await chromium.launch({executablePath:process.env.CHROME_PATH})
  t.after(() => browser.close())
  const page = await browser.newPage()
  page.setDefaultTimeout(5000)
  await page.goto(pathToFileURL(require.resolve('../outputs/Dokane.html')).href)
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

test('Pico quotes exact quantities and hands off only reviewed lines to POS', async t=>{
  const page=await shop(t)
  await page.setViewportSize({width:320,height:740})
  await page.evaluate(()=>{get(1).price=90.15;get(1).roman='chamal';language(1);openPico()})
  for(const phrase of ['price for 2 rice','२ चामलको कति पर्छ?','2 chamal kati parcha']){
    await page.evaluate(q=>ask(q),phrase)
    assert.equal(await page.locator('.picoQuote output').textContent(),await page.evaluate(()=>money(180.3)))
    assert.equal(await page.evaluate(()=>$('pico').scrollWidth<=$('pico').clientWidth),true)
  }
  assert.equal(await page.evaluate(()=>cart.length),0)
  await page.click('.picoQuote button')
  assert.deepEqual(await page.evaluate(()=>[page,cart[0].qty,get(1).stock,db.bills.length]),[5,2,3,0])
  await page.evaluate(()=>ask('2 rice'))
  assert.ok(await page.locator('.picoQuote button').isDisabled())
  await page.fill('.picoQuote input','1')
  await page.click('.picoQuote button')
  assert.equal(await page.evaluate(()=>cart[0].qty),3)
})

test('Shopping list combines demand with minimums, labels missing costs and exports only selected lines',async t=>{
  const page=await shop(t)
  await page.evaluate(()=>{
    get(1).unitCost=70.15
    const time=Date.now(),lines=[{...get(1),qty:4}]
    db.bills=[{time,lines},{time,lines,voided:true}]
    db.requests=[{time,id:1,qty:2}]
    db.items.push({id:2,name:'Tea',stock:1,minimum:3,unit:'packet',price:500},
      {id:3,name:'Old',stock:0,minimum:5,archived:true},
      {id:4,name:'Unknown',stock:0,minimum:8,stockPending:true})
  })
  for(const [width,locale,phrase] of [[320,1,'के किन्ने?'],[390,2,'ke lyaune'],[1280,0,'what should I buy?']]){
    await page.setViewportSize({width,height:760})
    await page.evaluate(async ([l,q])=>{language(l);openPico();await ask(q)},[locale,phrase])
    assert.deepEqual(await page.locator('#buyPlan input').evaluateAll(nodes=>nodes.map(x=>x.value)),['3','2'])
    assert.equal(await page.evaluate(()=>$('modal').scrollWidth<=$('modal').clientWidth),true)
    assert.equal(await page.locator('#buyPlan output strong').textContent(),await page.evaluate(()=>money(210.45)))
    if(locale)await page.evaluate(()=>$('modal').close())
  }
  assert.match(await page.locator('#buyPlan output').textContent(),/Known costs only/)
  await page.locator('#buyPlan input').last().fill('0')
  await page.locator('#buyPlan input').first().fill('2.5')
  assert.ok(await page.locator('#buyPlan button').isDisabled())
  await page.locator('#buyPlan input').first().fill('2')
  const rows=await page.evaluate(async()=>{
    await loadTool('sheet')
    let result
    XLSX.writeFile=book=>{result=XLSX.utils.sheet_to_json(book.Sheets[book.SheetNames[0]],{header:1})}
    $('buyPlan').requestSubmit()
    return result.slice(2)
  })
  assert.deepEqual(rows,[['Rice','A',2,'kg',70.15,140.3]])
  assert.deepEqual(await page.evaluate(()=>[get(1).stock,cart.length,db.bills.length]),[3,0,2])
})

test('Scanning from Pico on the POS screen shows a quote before touching the bill', async t=>{
  const page=await shop(t)
  await page.evaluate(()=>{go(5);openPico()})
  await page.click('#assistant button[type=button]')
  await page.click('.scanOptions button:last-child')
  await page.fill('#codeText','A')
  await page.press('#codeText','Enter')
  await page.locator('.picoQuote').waitFor()
  assert.deepEqual(await page.evaluate(()=>[cart.length,!!call,get(1).stock]),[0,false,3])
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
