import NaturalLanguage
import Foundation
let data = FileHandle.standardInput.readDataToEndOfFile()
let items = try JSONDecoder().decode([String].self,from:data)
if let model = NLEmbedding.sentenceEmbedding(for: .simplifiedChinese) {
 let vectors=items.map{model.vector(for:$0) ?? []}
 FileHandle.standardOutput.write(try JSONEncoder().encode(vectors))
}
