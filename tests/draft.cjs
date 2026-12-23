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
  let liveText,socket,audioBytes,videoBytes,readPrice,match
  await p.routeWebSocket('**/api/live*',ws=>{
   socket=ws
   ws.onMessage(raw=>{
    if(raw[0]===1)audioBytes=raw.length-1
    if(raw[0]===2)videoBytes=raw.length-1
    if(typeof raw==='string'&&JSON.parse(raw).text)liveText=JSON.parse(raw).text
    if(typeof raw==='string'&&JSON.parse(raw).readPrice){
     if(JSON.parse(raw).possible){
      ws.send(JSON.stringify({shopAnswer:'Is this Sample Tea? 140 rupees.',matched:false}))
      return
     }
     readPrice=JSON.parse(raw).readPrice
     ws.send(JSON.stringify({shopAnswer:'Sample Tea · Rs. 140',matched:true}))
    }
    if(typeof raw==='string'&&JSON.parse(raw).matchId)match=JSON.parse(raw).item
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
  await p.click('.picoCenter')
  await p.selectOption('#limitMinutes','1')
  await p.click('#talk')
  await p.waitForFunction(()=>call?.ready)
  const gains=await p.evaluate(async()=>{
   const levels=[]
   for(const frequency of [1000,8000]){
    const ctx=new OfflineAudioContext(1,4800,48000)
    const tone=ctx.createOscillator()
    tone.frequency.value=frequency
    tone.connect(picoOutput(ctx))
    tone.start()
    levels.push(Math.max(...(await ctx.startRendering()).getChannelData(0).slice(480)))
   }
   return levels
  })
  assert.ok(gains[0]>.8&&gains[0]<.94&&gains[1]<.45)
  await p.click('#liveSales')
  socket.send(Buffer.alloc(24000))
  await p.locator('#yieldVoice').waitFor()
  await p.click('#yieldVoice')
  await p.waitForFunction(()=>!call.audio.size&&!call.listenAt)
  socket.send('{"complete":true}')
  await p.waitForFunction(()=>call.turnDone)
  for(const width of [1280,390]){
   await p.setViewportSize({width,height:844})
   assert.deepEqual(await p.evaluate(()=>{
    const c=call, packets=[], original=c.ws.send
    c.ws.send=data=>packets.push(data.byteLength)
    try{
     const frame=n=>sendMic(c,new Int16Array(512).fill(n))
     playPcm(c,new Int16Array(24000).buffer)
     frame(20);frame(5000);frame(20)
     const quiet=c.audio.size===1&&!packets.length
     frame(4000);frame(4000);frame(4000)
     const cut=!c.audio.size&&c.skipReply
     playPcm(c,new Int16Array(512).buffer)
     return [quiet,cut,c.audio.size,packets]
    }finally{c.ws.send=original}
   }),[true,true,0,Array(6).fill(1025)])
   socket.send('{"interrupted":true}')
   await p.waitForFunction(()=>!call.skipReply)
   socket.send(Buffer.alloc(24000))
   socket.send('{"complete":true}')
   await p.waitForFunction(()=>call.turnDone&&call.audio.size)
   await p.evaluate(()=>yieldVoice())
   assert.equal(await p.evaluate(()=>call.skipReply),false)
  }
  const draft=()=>socket.send(JSON.stringify({draft:{name:'Sample Tea',price:140}}))
  draft()
  const box=p.locator('#draftReview')
  assert.equal(await box.locator('[name=price]').inputValue(),'140')
  assert.equal(await box.locator('[name=stock]').inputValue(),'')
  assert.ok(await box.locator('[type=submit]').isDisabled())
  socket.send(JSON.stringify({draft:{stock:3}}))
  await p.waitForFunction(()=>document.querySelector('#draftReview [name=stock]').value==='3')
  assert.equal(await box.locator('[name=price]').inputValue(),'140')
  await box.getByText('Cancel').click()
  assert.equal(await p.evaluate(()=>active().length),0)
  await p.click('#liveCam')
  await p.waitForFunction(()=>document.querySelector('#liveVideo').readyState>=2)
  draft()
  await box.locator('img').waitFor()
  await box.getByText('Remove photo').click()
  await box.getByText('Take photo').click()
  await box.getByText('Retake').click()
  const photo=await box.locator('img').getAttribute('src')
  socket.send(JSON.stringify({draft:{stock:4}}))
  await box.locator('[type=submit]:enabled').waitFor()
  assert.equal(await box.locator('img').getAttribute('src'),photo)

  await box.locator('[type=submit]').click()
  await box.getByText(/Saved/).waitFor()
  socket.send(JSON.stringify({draft:{name:'Sample Tea',price:140,stock:4}}))
  await box.locator('[type=submit]').click()
  await box.getByText(/already exists/).waitFor()
  assert.match(liveText,/sales and gross profit/)
  assert.equal(audioBytes,1024)
  assert.ok(videoBytes>0)
  await p.click('#endLive')
  assert.ok(await p.evaluate(()=>!call&&!$('pico').open))
  assert.ok(await p.locator('.picoCenter').isVisible())
  await p.reload()
  await p.waitForFunction(()=>document.title.includes('PostgreSQL')&&!document.body.inert)
  assert.ok(await p.evaluate(()=>active()[0].photo.startsWith('data:image/jpeg;base64,')))
  assert.equal(await p.evaluate(()=>!!pending(active()[0])),false)
  // Simulate a stale price on the open quote. The handoff must recheck PostgreSQL.
  await p.evaluate(()=>{
   revision--
   explain({...active()[0],price:99},2)
  })
  await p.click('.picoQuote button')
  await p.getByText('Item updated. Check again.').waitFor()
  assert.deepEqual(await p.evaluate(()=>[cart.length,document.querySelector('.picoQuote output').textContent]),[0,'Rs. 280.00'])
  await p.click('.picoQuote button')
  await p.waitForFunction(()=>cart.length===1)
  assert.deepEqual(await p.evaluate(()=>[cart[0].qty,cart[0].price,active()[0].stock]),[2,140,4])
  await p.evaluate(()=>{cart=[]})
  await p.evaluate(()=>go(5))
  await p.locator('.tile .addline').click()
  await p.waitForFunction(()=>cart.length===1&&!document.body.inert)
  await p.reload()
  await p.waitForFunction(()=>document.title.includes('PostgreSQL')&&!document.body.inert)
  assert.deepEqual(await p.evaluate(()=>active().map(x=>[x.price,x.stock])),[[140,4]])
  await p.evaluate(()=>{go(5);openPico()})
  await p.click('#assistant button[type=button]')
  const image=await p.evaluate(()=>active()[0].photo.split(',')[1])
  await p.locator('#upload').setInputFiles({name:'tea.jpg',mimeType:'image/jpeg',buffer:Buffer.from(image,'base64')})
  await p.locator('#matches button').filter({hasText:'Sample Tea'}).first().click({timeout:20000})
  await p.locator('.picoQuote').waitFor()
  assert.deepEqual(await p.evaluate(()=>[document.querySelector('.picoQuote output').textContent,cart.length,!!call]),['Rs. 140.00',0,false])
  await p.evaluate(()=>{closePico();go(0)})
  await p.evaluate(()=>scan())
  await p.click('#takePhoto')
  await p.waitForFunction(()=>document.getElementById('scanPreview').videoWidth>0)
  await p.click('#takePhoto')
  await p.locator('#matches button').first().waitFor({timeout:20000})
  await p.keyboard.press('Escape')
  assert.equal(await p.evaluate(async()=>await matchPhoto(active()[0].photo)),await p.evaluate(()=>active()[0].id))
  assert.equal(await p.evaluate(async()=>{
    const img=new Image();img.src=active()[0].photo;await img.decode()
    const c=document.createElement('canvas');c.width=img.width;c.height=img.height
    c.getContext('2d').drawImage(img,0,0)
    return matchPhoto(c.toDataURL('image/jpeg',.87))
  }),await p.evaluate(()=>active()[0].id))
  assert.equal(await p.evaluate(async()=>(await (await shopFetch('/api/product/'+active()[0].id)).json()).price_paisa),14000)
  await p.click('.picoCenter')
  await p.selectOption('#limitMinutes','1')
  await p.click('#talk')
  await p.waitForFunction(()=>call?.ready)
  assert.equal(await p.evaluate(async()=>{
    const c=document.createElement('canvas')
    c.width=640;c.height=480
    const g=c.getContext('2d')
    g.fillStyle='white';g.fillRect(0,0,640,480)
    g.fillStyle='#175438';g.fillRect(150,26,340,428)
    g.fillStyle='#ffc147';g.fillRect(150,110,340,180)
    const photo=c.toDataURL()
    const image=new Image();image.src=photo;await image.decode()
    g.drawImage(image,-6.4,-4.8,652.8,489.6)
    g.fillStyle='rgba(0,0,0,.05)';g.fillRect(0,0,640,480)
    const frame=c.toDataURL('image/jpeg',.8)
    return matchPhoto(frame,[{id:7,photo}])
  }),7)
  await p.evaluate(()=>{draftPhoto=()=>active()[0].photo})
  await p.click('#liveCam')
  await p.locator('#shopAnswer').filter({hasText:/Sample Tea.*140/}).waitFor()
  const id=await p.evaluate(()=>active()[0].id)
  assert.equal(await p.evaluate(async()=>{
    const x=active()[0],choices=[]
    const result=await matchPhoto(x.photo,[x,{...x,id:x.id+1}],choices)
    return result===null&&choices.length===2
  }),true)
  assert.equal(readPrice,id,'Camera should request spoken price without a button tap')
  // Simulate an inconclusive object match, then confirm the suggestion.
  await p.evaluate(async()=>{
    const original=cameraItem
    const c=document.createElement('canvas')
    c.width=c.height=60
    c.getContext('2d').fillRect(0,0,60,60)
    draftPhoto=()=>c.toDataURL('image/jpeg')
    try{
      cameraItem=async(src,choices,hint)=>{
        choices.push(active()[0])
        hint.candidate=active()[0].id
        return null
      }
      await checkCamera(call,true)
    }finally{cameraItem=original}
  })
  await p.locator('#shopAnswer').filter({hasText:/Is this Sample Tea/}).waitFor()
  const option=p.locator('#shopAnswer button')
  assert.match(await option.textContent(),/Sample Tea.*140/)
  await option.click()
  await p.waitForFunction(()=>!$('shopAnswer').querySelector('button')&&$('shopAnswer').textContent.includes('140'))
  await p.click('#learnView button')
  await p.waitForFunction(()=>!writing&&active()[0].views?.length===1)
  assert.equal(await p.evaluate(async()=>{
   const data=await (await shopFetch('/api/workspace')).json()
   const items=data.payload.items
   draftPhoto=()=>active()[0].photo
   return matchPhoto(items[0].views[0],items)
  }),id)
  assert.equal(await p.evaluate(()=>call.limit),1)
  await p.click('#photoPrice')
  await p.waitForFunction(()=>!call.photoJob)
  socket.send(JSON.stringify({matchId:'lookup-test'}))
  await p.waitForFunction(()=>!call.photoJob)
  await p.evaluate(()=>{call.deadline=Date.now()-1;tickLive(call)})
  assert.ok(await p.evaluate(()=>!call&&!$('pico').open))
  assert.equal(readPrice,id)
  assert.equal(match,id)
  if(process.env.RACK_DEMO){
   p.setDefaultTimeout(45000)
   await p.evaluate(async()=>{db.items[0].name=db.items[0].np='Pin holder';await save();go(1)})
   await p.click('.rackLaunch')
   await p.fill('#rackName','Rack B')
   await p.setInputFiles('#rackFile',process.env.RACK_DEMO)
   await p.click('#scanRack')
   await p.waitForFunction(()=>!document.querySelector('#rackFile').disabled)
   console.log(await p.locator('#rackNote').innerText())
   assert.equal(await p.locator('.rackHit').count(),1)
   await p.click('.rackHit')
   if(process.env.RACK_STUB){
    await p.locator('#rackPhoto').click({position:{x:70,y:70}})
    await p.fill('#landmark','By the notebooks')
   }
   await p.click('#saveRack')
   await p.waitForFunction(()=>!document.querySelector('#modal').open&&!document.body.inert)
   await p.reload()
   await p.waitForFunction(()=>document.title.includes('PostgreSQL')&&!document.body.inert)
   await p.evaluate(()=>ask('Where is the pin holder?'))
   await p.locator('#answer .rackPin').waitFor()
   if(process.env.RACK_STUB)assert.match(await p.evaluate(()=>active()[0].shelf),/By the notebooks/)
   console.log(await p.evaluate(()=>[active()[0].shelf,db.racks[0].hits[0].box]))
   if(process.env.RACK_SCREENSHOT)await p.locator('#answer .rackPreview').screenshot({path:process.env.RACK_SCREENSHOT})
  }
  console.log('Mobile review, cancellation, duplicate check and reload passed')
 }finally{await browser.close()}
})()
