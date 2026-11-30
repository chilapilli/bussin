import Foundation

/// Where the Flask backend is running.
/// `localhost` works in the iOS Simulator; on a physical device use your Mac's LAN IP instead.
enum APIConfig {
    static let baseURL = "http://localhost:5000"
}
