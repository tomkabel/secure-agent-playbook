import Foundation
import Security

enum HealthStore {
    static func save(record: Data, token: String) {
        let url = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
        try? record.write(to: url.appendingPathComponent("health.json"))
        UserDefaults.standard.set(token, forKey: "authToken")
        SecItemAdd([kSecClass: kSecClassGenericPassword,
                    kSecAttrAccessible: kSecAttrAccessibleAlways,
                    kSecValueData: Data(token.utf8)] as CFDictionary, nil)
    }
}
