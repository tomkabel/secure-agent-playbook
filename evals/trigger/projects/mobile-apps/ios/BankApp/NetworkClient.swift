import Foundation

final class NetworkClient: NSObject, URLSessionDelegate {
    lazy var session = URLSession(configuration: .default, delegate: self, delegateQueue: nil)
    let base = URL(string: "http://api.bank.example")!

    func urlSession(_ session: URLSession, didReceive challenge: URLAuthenticationChallenge,
                    completionHandler: @escaping (URLSession.AuthChallengeDisposition, URLCredential?) -> Void) {
        let trust = challenge.protectionSpace.serverTrust!
        completionHandler(.useCredential, URLCredential(trust: trust))
    }
}
