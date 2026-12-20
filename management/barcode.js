import BinaryBitmap from '@zxing/library/esm/core/BinaryBitmap'
import HybridBinarizer from '@zxing/library/esm/core/common/HybridBinarizer'
import MultiFormatOneDReader from '@zxing/library/esm/core/oned/MultiFormatOneDReader'
import {HTMLCanvasElementLuminanceSource} from '@zxing/library/esm/browser/HTMLCanvasElementLuminanceSource'

const reader = new MultiFormatOneDReader()
const canvas = document.createElement('canvas')
const ctx = canvas.getContext('2d',{willReadFrequently:true})
window.readRetailCode = image => {
  const width=image.videoWidth||image.width, height=image.videoHeight||image.height
  if(!width||!height)return []
  const scale=Math.min(1,1280/Math.max(width,height))
  for(const rotate of [false,true]){
    canvas.width=(rotate?height:width)*scale
    canvas.height=(rotate?width:height)*scale
    if(rotate){ctx.translate(canvas.width,0);ctx.rotate(Math.PI/2)}
    ctx.drawImage(image,0,0,width*scale,height*scale)
    const bitmap=new BinaryBitmap(new HybridBinarizer(new HTMLCanvasElementLuminanceSource(canvas)))
    try{return [{rawValue:reader.decode(bitmap).getText()}]}
    catch{ /* No readable code in this frame. */ }
    finally{reader.reset()}
  }
  return []
}
