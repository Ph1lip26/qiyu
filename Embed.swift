import NaturalLanguage
import Foundation
let data = FileHandle.standardInput.readDataToEndOfFile()
let items = try JSONDecoder().decode([String].self,from:data)
if CommandLine.arguments.contains("--pinyin") {
 let keys=items.map { item -> String in
  let converted=item.applyingTransform(.mandarinToLatin,reverse:false) ?? ""
  return converted.folding(options:.diacriticInsensitive,locale:Locale(identifier:"en_US_POSIX")).lowercased()
 }
 FileHandle.standardOutput.write(try JSONEncoder().encode(keys))
} else if let model = NLEmbedding.sentenceEmbedding(for: .simplifiedChinese) {
 let vectors=items.map{model.vector(for:$0) ?? []}
 FileHandle.standardOutput.write(try JSONEncoder().encode(vectors))
}
