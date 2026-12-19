const {chromium} = require('playwright')
const assert = require('node:assert/strict')
;(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROME_PATH})
  try {
    const context=await browser.newContext()
    const home='http://127.0.0.1:8766/'
    const page=await context.newPage()
    page.setDefaultTimeout(6500)
    page.on('pageerror',err=>console.error(err.message))
    await page.goto(home)
    await page.fill('[name=code]',process.env.CODE)
    await page.click('button')
    const ready=p=>p.waitForFunction(()=>document.title.includes('PostgreSQL')&&!document.body.inert)
    await ready(page)
    await page.evaluate(async()=>{
      db.items.push({id:1,name:'Rice',np:'चामल',unit:'kg',stock:3,sku:'A',shelf:'S',price:90})
      await save()
    })
    const second=await context.newPage()
    await second.goto(home)
    await ready(second)
    assert.equal(await second.evaluate(()=>get(1).stock),3)
    const posts=[]
    await page.route('**/api/register',async route=>{
      posts.push(route.request().postDataJSON())
      if(posts.length===1){
        assert.equal((await route.fetch()).status(),200)
        await route.abort()
      }else await route.continue()
    })
    await page.evaluate(async()=>{go(5);addCart(1);await checkout()})
    assert.equal(posts.length,2)
    assert.deepEqual(posts[0],posts[1])
    assert.equal(await second.evaluate(async()=>{
      openPico()
      await ask('A')
      return get(1).stock
    }),2)
    await page.reload()
    await ready(page)
    assert.deepEqual(await page.evaluate(()=>[get(1).stock,db.bills.length,localStorage.getItem(key)]),[2,1,null])
    page.once('dialog', d=>d.accept())
    await page.evaluate(()=>voidBill(0))
    assert.equal(posts[2].action,'void')
    await page.reload()
    await ready(page)
    assert.deepEqual(await page.evaluate(()=>[get(1).stock,!!db.bills[0].voided]),[3,true])
    console.log('Lost response retry, second-tab Pico lookup, reload and void passed')
  } finally {await browser.close()}
})()
