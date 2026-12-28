import Cocoa
import WebKit
import PDFKit
import Vision
import ImageIO

func recognize(_ image:CGImage)->String{
 let request=VNRecognizeTextRequest()
 request.recognitionLevel = .accurate
 request.recognitionLanguages=["zh-Hans","en-US"]
 request.usesLanguageCorrection=true
 do{try VNImageRequestHandler(cgImage:image).perform([request])}catch{return ""}
 return (request.results ?? []).compactMap{$0.topCandidates(1).first?.string}.joined(separator:"\n")
}
func thumb(_ data:Data)->CGImage?{
 guard let src=CGImageSourceCreateWithData(data as CFData,nil) else{return nil}
 return CGImageSourceCreateThumbnailAtIndex(src,0,[kCGImageSourceCreateThumbnailFromImageAlways:true,kCGImageSourceCreateThumbnailWithTransform:true,kCGImageSourceThumbnailMaxPixelSize:2048] as CFDictionary)
}

import Darwin

import AppKit
import Carbon

final class QuickKey {
    private let action: () -> Void
    private var ref: EventHotKeyRef?
    private var handler: EventHandlerRef?
    private(set) var ok = false

    init(_ callback: @escaping () -> Void) {
        action = callback
        let id = EventHotKeyID(signature: QuickKey.sig, id: 1)
        guard RegisterEventHotKey(UInt32(kVK_Space), UInt32(optionKey), id,
                                  GetApplicationEventTarget(), 0, &ref) == noErr else { return }
        var spec = EventTypeSpec(eventClass: OSType(kEventClassKeyboard),
                                 eventKind: UInt32(kEventHotKeyPressed))
        let err = InstallEventHandler(GetApplicationEventTarget(), { _, event, user in
            guard let event, let user else { return OSStatus(eventNotHandledErr) }
            var hid = EventHotKeyID()
            let st = GetEventParameter(event, EventParamName(kEventParamDirectObject),
                                       EventParamType(typeEventHotKeyID), nil,
                                       MemoryLayout<EventHotKeyID>.size, nil, &hid)
            guard st == noErr, hid.signature == QuickKey.sig, hid.id == 1 else {
                return OSStatus(eventNotHandledErr)
            }
            let key = Unmanaged<QuickKey>.fromOpaque(user).takeUnretainedValue()
            if Thread.isMainThread { key.action() }
            else { DispatchQueue.main.async { key.action() } }
            return noErr
        }, 1, &spec, Unmanaged.passUnretained(self).toOpaque(), &handler)
        guard err == noErr else {
            if let r = ref { _ = UnregisterEventHotKey(r) }
            ref = nil
            handler = nil
            return
        }
        ok = true
    }

    deinit {
        if let h = handler { _ = RemoveEventHandler(h) }
        if let r = ref { _ = UnregisterEventHotKey(r) }
    }

    private static let sig = OSType(0x514B4559) // "QKEY"
}


let support = FileManager.default.urls(for:.applicationSupportDirectory,in:.userDomainMask)[0].appendingPathComponent("QiyuLocal")
let q = support.appendingPathComponent("runtime").resolvingSymlinksInPath()
let test = CommandLine.arguments.contains("--ui-test")
let assets = Bundle.main.resourceURL!
let tempRoot = ProcessInfo.processInfo.environment["TMPDIR"].map { URL(fileURLWithPath:$0, isDirectory:true) } ?? FileManager.default.temporaryDirectory
let base = test ? tempRoot.appendingPathComponent("QiyuTest") : support
let store = base.appendingPathComponent("history.json")
typealias Obj = [String:Any]
func encoded(_ x:Any)->Data { (try? JSONSerialization.data(withJSONObject:x,options:[.fragmentsAllowed])) ?? Data() }
class Host:NSObject,NSApplicationDelegate,NSWindowDelegate,WKScriptMessageHandler,WKUIDelegate,WKNavigationDelegate {
 var project:String?
 var hot:QuickKey?
 var original:NSRect?
 var ready=false
 var pending:String?
 func configure(_ on:Bool){
  if !on {hot=nil;return}
  if hot==nil && !test{
   hot=QuickKey { [weak self] in self?.reveal("") }
   if hot?.ok != true {hot=nil;send(["event":"keyError"])}
  }
 }
 func reveal(_ text:String){
  if test{return}
  guard ready else {pending=text;return}
  win.makeKeyAndOrderFront(nil);NSApp.activate(ignoringOtherApps:true)
  send(["event":"quick","text":text])
 }
 @objc func askSelection(_ pasteboard:NSPasteboard,userData:String?,error:AutoreleasingUnsafeMutablePointer<NSString?>){
  if let text=pasteboard.string(forType:.string){reveal(text)}
 }
 var win:NSWindow!
 var web:WKWebView!
 var proc:Process?
 var writer:FileHandle?
 var locked=false
 var busy=false
 var mode=0
 var token=0
 func send(_ data:Obj){
  let str=String(decoding:encoded(data),as:UTF8.self)
  web.evaluateJavaScript("window.receive("+str+")",completionHandler:nil)
 }
 func stop(){
  token+=1
  let old=proc
  proc=nil; writer=nil; busy=false
  if let p=old,p.isRunning { p.terminate()
   DispatchQueue.main.asyncAfter(deadline:.now()+1.5){ if p.isRunning {kill(p.processIdentifier,SIGKILL)} }
  }
 }
 func launch(_ port:Int) throws {
  let p=Process(), ip=Pipe(),op=Pipe()
  p.executableURL=q.appendingPathComponent("venv/bin/python")
  p.arguments=["-Bu",assets.appendingPathComponent("worker.py").path]
  p.currentDirectoryURL=q
  p.environment=["QIYU_SUPPORT":base.path,"PATH":"/usr/bin:/bin:/usr/sbin:/sbin","HOME":q.path+"/home","TMPDIR":q.path+"/tmp/","HF_HOME":q.path+"/hf","HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1","Q_RUNTIME":q.path,"HF_HUB_DISABLE_TELEMETRY":"1","TOKENIZERS_PARALLELISM":"false","LANG":"en_US.UTF-8","PYTHONUTF8":"1"]
  p.standardInput=ip;p.standardOutput=op;p.standardError=FileHandle.nullDevice
  try p.run()
  proc=p;writer=ip.fileHandleForWriting;mode=port;token+=1
  let gen=token, handle=op.fileHandleForReading
  DispatchQueue.global(qos:.userInitiated).async {
   var buf=Data()
   while true {
    let d=handle.availableData
    if d.isEmpty {break}
    buf.append(d)
    while let idx=buf.firstIndex(of:10) {
     let line=buf.prefix(upTo:idx)
     if let event=try? JSONSerialization.jsonObject(with:line) as? Obj {
      DispatchQueue.main.async {
       guard self.token==gen else{return}
       let kind=event["event"] as? String ?? ""
       if ["done","models","error"].contains(kind){self.busy=false}
       self.send(event)
       if kind=="error" || kind=="idle" || (port != 0 && ["done","models"].contains(kind)){ self.stop() }
      }
     }
     buf.removeSubrange(...idx)
    }
   }
   DispatchQueue.main.async {
    if self.token==gen{
     let b=self.busy;self.stop()
     self.send(["event":b ? "error":"idle","text":"本机推理进程已退出。请重试或检查可用内存。"])
    }
   }
  }
 }
 func userContentController(_ u:WKUserContentController,didReceive msg:WKScriptMessage){
  guard msg.frameInfo.isMainFrame,let data=msg.body as? Obj,let action=data["op"] as? String else{return}
  if test {
   print("action",action)
   let sample=base.appendingPathComponent("Sample")
   if action=="ask" && FileManager.default.fileExists(atPath:sample.path) {project=sample.path}
  }
  switch action{
  case "ready":
   ready=true;configure(data["hot"] as? Bool == true)
   if let t=pending {pending=nil;reveal(t)}
  case "project":
   guard !busy else{return}
   let panel=NSOpenPanel()
   panel.canChooseFiles=false;panel.canChooseDirectories=true;panel.allowsMultipleSelection=false
   panel.prompt="授权此文件夹";panel.message="仅供本次打开栖语期间的工作台使用。请选择具体项目，避免包含私人或敏感文件。"
   panel.beginSheetModal(for:win){ result in
    if result == .OK,let path=panel.url?.resolvingSymlinksInPath().path {
     self.project=path;self.send(["event":"project","path":path])
    }
   }
  case "forgetProject":
   project=nil;send(["event":"project","path":""])
  case "hot":configure(data["hot"] as? Bool == true)
  case "compact":
   if !test && original==nil && !win.styleMask.contains(.fullScreen){
    original=win.frame;win.setContentSize(NSSize(width:760,height:540));win.center()
   }
  case "back":
   if let frame=original{win.setFrame(frame,display:true);original=nil}
   win.orderOut(nil);NSApp.hide(nil)
  case "export":
   guard let text=data["text"] as? String else{return}
   let panel=NSSavePanel();panel.nameFieldStringValue="栖语问答.md"
   panel.beginSheetModal(for:win){ r in
    if r == .OK, let url=panel.url{
     do{try text.write(to:url,atomically:true,encoding:.utf8);self.send(["event":"notice","text":"已导出 Markdown"])}
     catch{self.send(["event":"notice","text":"未能保存文件"])}
    }
   }
  case "init":
   do {
    try FileManager.default.createDirectory(at:base,withIntermediateDirectories:true,attributes:[.posixPermissions:0o700])
    var state:Obj=[:]
    if FileManager.default.fileExists(atPath:store.path){
     guard let obj=try JSONSerialization.jsonObject(with:Data(contentsOf:store)) as? Obj,obj["chats"] is [Obj] else{throw CocoaError(.fileReadCorruptFile)}
     state=obj
    }
    let builtins = ["Qwen3.5-4B-4bit","Qwen3.5-4B-Uncensored-4bit","Qwen3.5-9B-Uncensored-4bit","Qwen3.5-4B-6bit","gemma-4-e4b-it-4bit"].filter {
     FileManager.default.fileExists(atPath:q.appendingPathComponent("models/\($0)/verified.local").path)
    }
    send(["event":"init","state":state,"test":test,"builtins":builtins])
   }catch{locked=true;send(["event":"locked"])}
  case "save":
   if !locked, let obj=data["state"] as? Obj {
    do{try encoded(obj).write(to:store,options:.atomic)}catch{send(["event":"saveError"])}
   }
  case "copy":
   if let s=data["text"] as? String {NSPasteboard.general.clearContents(); NSPasteboard.general.setString(s,forType:.string)}
  case "drag":if let e=NSApp.currentEvent,e.type == .leftMouseDown {win.performDrag(with:e)}
  case "stop": stop();send(["event":"idle"])
  case "pdf","docx","image","xlsx":
   guard let raw=data["bytes"] as? String,let file=Data(base64Encoded:raw) else{return}
   let name=data["name"] as? String ?? "文档"
   func deliver(_ body:String,_ label:String){
    send(["event":"document","name":label,"text":String(body.prefix(14001))])
   }
   if action=="xlsx"{
    DispatchQueue.global(qos:.userInitiated).async{
     let reader=Process(),input=Pipe(),output=Pipe()
     reader.executableURL=q.appendingPathComponent("venv/bin/python")
     reader.arguments=["-IB",assets.appendingPathComponent("sheet.py").path]
     reader.standardInput=input;reader.standardOutput=output;reader.standardError=FileHandle.nullDevice
     var text=""
     do{
      try reader.run()
      try input.fileHandleForWriting.write(contentsOf:file)
      try input.fileHandleForWriting.close()
      text=String(decoding:output.fileHandleForReading.readDataToEndOfFile(),as:UTF8.self)
      reader.waitUntilExit()
     }catch{if reader.isRunning{reader.terminate()}}
     let value=text
     DispatchQueue.main.async{deliver(value,name+" · 单元格值")}
    }
    return
   }
   if action=="image"{
    DispatchQueue.global(qos:.userInitiated).async{
     let text=thumb(file).map(recognize) ?? ""
     DispatchQueue.main.async{deliver(String(text.prefix(4000)),name)}
    }
    return
   }
   if action=="pdf",let pdf=PDFDocument(data:file),pdf.pageCount>0 {
    let n=pdf.pageCount,alert=NSAlert()
    alert.messageText="选择 PDF 页码 · 共 \(n) 页"
    alert.informativeText="输入单页或连续范围，如 3-7。每次最多 100 页，扫描页自动识别前 10 张。"
    let field=NSTextField(frame:NSRect(x:0,y:0,width:260,height:26))
    field.stringValue="1-\(min(n,10))";alert.accessoryView=field
    alert.addButton(withTitle:"读取");alert.addButton(withTitle:"取消")
    alert.beginSheetModal(for:win){result in
     let nums=field.stringValue.replacingOccurrences(of:" ",with:"").components(separatedBy:"-")
     guard result == .alertFirstButtonReturn,nums.count<=2,let start=Int(nums.first ?? ""),let end=Int(nums.last ?? ""),start>=1,end<=n,end>=start,end-start<100 else {
      self.send(["event":"document","cancel":true])
      if result == .alertFirstButtonReturn{self.send(["event":"notice","text":"页码无效，请重新选择"])}
      return
     }
     DispatchQueue.global(qos:.userInitiated).async{
     var content="",missing=0,ocrPages=0
     for i in start...end{
      var text=pdf.page(at:i-1)?.string?.trimmingCharacters(in:.whitespacesAndNewlines) ?? ""
      if text.isEmpty,ocrPages<10,let page=pdf.page(at:i-1){
       ocrPages+=1
       let image=page.thumbnail(of:NSSize(width:1536,height:2048),for:.mediaBox)
       if let cg=image.cgImage(forProposedRect:nil,context:nil,hints:nil){text=recognize(cg)}
      }
      if text.isEmpty{missing+=1;continue}
      content+="【第 \(i) 页】\n"+text+"\n"
      if content.utf16.count>14000{break}
     }
     let body=content,skipped=missing
     DispatchQueue.main.async{deliver(body,"\(name) · \(start)–\(end) / \(n) 页"+(skipped>0 ? " · \(skipped) 页无文字":""))}
     }
    }
   }else if action=="docx"{
    deliver((try? NSAttributedString(data:file,options:[.documentType:NSAttributedString.DocumentType.officeOpenXML],documentAttributes:nil).string) ?? "",name)
   }else{deliver("",name)}
  case "decision":
   guard busy,mode==0,let file=writer else{return}
   do {try file.write(contentsOf:encoded(data)+Data([10]))}
   catch {stop();send(["event":"error","text":"确认未送达，请检查文件状态。"])}
  case "ask","list","timer":
   if action=="timer" && (proc==nil || busy){return}
   if busy{return}
   let port=data["port"] as? Int ?? 0
   if mode != port || proc?.isRunning != true {stop()}
   do{
    if proc==nil{try launch(port)}
    busy=action != "timer"
    var packetData=data
    packetData["hasFolder"] = project != nil
    packetData.removeValue(forKey:"project")
    if let form=data["agent"] as? Obj,form["mode"] as? String=="desk",let path=project,form["scope"] as? String=="folder",form["query"] as? String==path {
      packetData["project"]=path
    }
    let packet=encoded(packetData)+Data([10])
    guard let file=writer else{return}
    DispatchQueue.global().async {
     do{try file.write(contentsOf:packet)}catch{
      DispatchQueue.main.async{if self.writer === file {self.stop();self.send(["event":"error","text":"本机连接中断，请重新发送。"])}}
     }
    }
   }catch{stop();send(["event":"error","text":"未找到运行环境。请先运行随附的「安装运行环境.command」。"])}
  case "test": if test {try? encoded(data).write(to:base.appendingPathComponent("test.json"));NSApp.terminate(nil)}
  default:break
  }
 }
 func webView(_ webView:WKWebView,runOpenPanelWith parameters:WKOpenPanelParameters,initiatedByFrame frame:WKFrameInfo,completionHandler:@escaping ([URL]?)->Void){
  let panel=NSOpenPanel();panel.allowsMultipleSelection=true
  panel.beginSheetModal(for:win){v in completionHandler(v == .OK ? panel.urls:nil)}
 }
 func webView(_ w:WKWebView,decidePolicyFor action:WKNavigationAction,decisionHandler:@escaping (WKNavigationActionPolicy)->Void){
  if test {print("navigate", action.request.url as Any)}
  decisionHandler(action.request.url?.standardizedFileURL.path==assets.appendingPathComponent("index.html").standardizedFileURL.path ? .allow:.cancel)
 }
 func applicationDidFinishLaunching(_ n:Notification){
  setbuf(stdout,nil); if test {print("boot",assets)}
  signal(SIGPIPE,SIG_IGN);umask(0o077)
  let bar=NSMenu()
  func menu(_ name:String,_ items:[(String,String,String)]){
   let i=NSMenuItem();bar.addItem(i);let m=NSMenu(title:name);i.submenu=m
   for (title,a,k) in items{
    let item=m.addItem(withTitle:title,action:NSSelectorFromString(a),keyEquivalent:k)
    if a=="newChat:" || a=="prefs:" {item.target=self}
   }
  }
  menu("栖语",[("设置…","prefs:",","),("隐藏栖语","hide:","h"),("退出栖语","terminate:","q")])
  menu("文件",[("新对话","newChat:","n"),("关闭窗口","performClose:","w")])
  menu("编辑",[("撤销","undo:","z"),("重做","redo:","Z"),("剪切","cut:","x"),("复制","copy:","c"),("粘贴","paste:","v"),("全选","selectAll:","a")])
  menu("窗口",[("最小化","performMiniaturize:","m"),("缩放","performZoom:","")])
  let search=NSMenuItem();bar.addItem(search);let nav=NSMenu(title:"对话");search.submenu=nav
  for (name,key,action) in [("临时聊天","N",#selector(toggleTemp)),("搜索对话","k",#selector(searchChats)),("当前对话查找","f",#selector(findText))]{
   let item=nav.addItem(withTitle:name,action:action,keyEquivalent:key);item.target=self
  }
  if !test{NSApp.servicesProvider=self}
  if let menu=bar.items.first?.submenu {
   let services=NSMenu(title:"服务")
   let item=NSMenuItem(title:"服务",action:nil,keyEquivalent:"")
   item.submenu=services;menu.insertItem(item,at:1);NSApp.servicesMenu=services
  }
  NSApp.mainMenu=bar
  let cfg=WKWebViewConfiguration()
  if test {
   cfg.userContentController.addUserScript(WKUserScript(source:"window.onerror=function(m,s,l){window.webkit.messageHandlers.native.postMessage({op:'JS '+m+' '+l})}",injectionTime:.atDocumentStart,forMainFrameOnly:true))
  }
  cfg.websiteDataStore = .nonPersistent()
  cfg.userContentController.add(self,name:"native")
  web=WKWebView(frame:.zero,configuration:cfg);web.uiDelegate=self;web.navigationDelegate=self
  win=NSWindow(contentRect:NSRect(x:0,y:0,width:1110,height:760),styleMask:[.titled,.closable,.miniaturizable,.resizable,.fullSizeContentView],backing:.buffered,defer:false)
  win.title="栖语";win.titlebarAppearsTransparent=true;win.titleVisibility = .hidden;win.isReleasedWhenClosed=false
  win.contentMinSize=NSSize(width:760,height:540)
  win.delegate=self;win.contentView=web;win.center()
  if !test {win.setFrameAutosaveName("QiyuWindow");win.makeKeyAndOrderFront(nil);NSApp.activate(ignoringOtherApps:true)}
  if test {DispatchQueue.main.asyncAfter(deadline:.now()+4){ self.web.evaluateJavaScript("document.title+' '+typeof window.receive+' '+document.body.innerText.slice(0,80)"){a,e in print(a as Any,e as Any)} }}
  web.loadFileURL(assets.appendingPathComponent("index.html"),allowingReadAccessTo:assets)
 }
 @objc func toggleTemp(){send(["event":"temporary"])}
 @objc func searchChats(){send(["event":"search"])}
 @objc func findText(){send(["event":"find"])}
 func applicationShouldHandleReopen(_ sender:NSApplication,hasVisibleWindows flag:Bool)->Bool{
  if !flag{win.makeKeyAndOrderFront(nil)}
  return true
 }
 @objc func newChat(){send(["event":"new"])}
 @objc func prefs(){send(["event":"settings"])}
 func applicationShouldTerminateAfterLastWindowClosed(_ sender:NSApplication)->Bool{true}
 func applicationWillTerminate(_ notification:Notification){stop()}
 func webViewWebContentProcessDidTerminate(_ webView:WKWebView){stop();webView.reload()}
}
let app=NSApplication.shared
let host=Host()
app.setActivationPolicy(test ? .prohibited:.regular)
app.delegate=host
app.run()
