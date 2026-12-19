const {chromium}=require('playwright')
const assert=require('node:assert/strict')
;(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME_PATH,
  args:['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream']})
 try{
  const p=await browser.newPage({viewport:{width:390,height:844}})
  p.on('pageerror',e=>console.error(e.message))
  p.setDefaultTimeout(7000)
  const url='http://127.0.0.1:8767/'
  await p.route(url,async route=>{
   const response=await route.fetch({maxRedirects:0})
   await route.fulfill({response,body:(await response.text()).replaceAll('127.0.0.1:8766','127.0.0.1:8767')})
  })
  let socket,audioBytes,videoBytes
  await p.routeWebSocket('**/api/live*',ws=>{
   socket=ws
   ws.onMessage(raw=>{
    if(raw[0]===1)audioBytes=raw.length-1
    if(raw[0]===2)videoBytes=raw.length-1
    if(typeof raw==='string'&&JSON.parse(raw).productDrafts)ws.send('{"ready":true}')
   })
  })
  await p.goto(url)
  await p.getByText('Set up my existing shop').click()
  await p.fill('[name=code]',process.env.CODE)
  await p.fill('[name=username]','tester')
  await p.fill('[name=display_name]','Test')
  await p.fill('[name=password]',require('node:crypto').randomUUID())
  await p.click('button[type=submit]')
  await p.waitForFunction(()=>document.title.includes('PostgreSQL')&&!document.body.inert)
  await p.evaluate(()=>{openPico();lookupMode('live')})
  await p.click('#startLive')
  await p.waitForFunction(()=>call?.ready)
  const draft=()=>socket.send(JSON.stringify({draft:{name:'Sample Tea',price:140}}))
  draft()
  const box=p.locator('#draftReview')
  assert.equal(await box.locator('[name=price]').inputValue(),'140')
  assert.equal(await box.locator('[name=stock]').inputValue(),'0')
  await box.getByText('Cancel').click()
  assert.equal(await p.evaluate(()=>active().length),0)
  await p.click('#liveCam')
  await p.waitForFunction(()=>document.querySelector('#liveVideo').readyState>=2)
  draft()
  await box.locator('img').waitFor()
  await box.getByText('Remove photo').click()
  await box.getByText('Take photo').click()
  await box.getByText('Retake').click()
  await box.locator('[name=stock]').fill('4')
  await box.locator('[type=submit]').click()
  await box.getByText(/Saved/).waitFor()
  draft()
  await box.locator('[type=submit]').click()
  await box.getByText(/already exists/).waitFor()
  assert.equal(audioBytes,1024)
  assert.ok(videoBytes>0)
  await p.click('#endLive')
  await p.reload()
  await p.waitForFunction(()=>document.title.includes('PostgreSQL')&&!document.body.inert)
  assert.ok(await p.evaluate(()=>active()[0].photo.startsWith('data:image/jpeg;base64,')))
  assert.deepEqual(await p.evaluate(()=>active().map(x=>[x.price,x.stock])),[[140,4]])
  console.log('Mobile review, cancellation, duplicate check and reload passed')
 }finally{await browser.close()}
})()
