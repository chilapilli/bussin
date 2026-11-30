import SwiftUI

/// Entry point (`@main`): the app opens on the location screen, which pushes the
/// bus search home page once the user's location has been resolved by the backend.
@main
struct BussinApp: App {
    var body: some Scene {
        WindowGroup {
            NavigationStack {
                SupplyLocationView()
            }
        }
    }
}
