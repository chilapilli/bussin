import Foundation

class TimetableLaunchScreenViewModel: ObservableObject {
    @Published var liveLocationTimetable: LiveLocationTimetable? // Holds the fetched timetable data
    private var fetchTask: Task<Void, Never>?

    var busRoute: BusRoute
    var userLatitude: Double
    var userLongitude: Double
    var atcoAreaCode: String

    init(busRoute: BusRoute, userLatitude: Double, userLongitude: Double, atcoAreaCode: String) {
        self.busRoute = busRoute
        self.userLatitude = userLatitude
        self.userLongitude = userLongitude
        self.atcoAreaCode = atcoAreaCode
    }

    // MARK: - Fetch Timetable from API
    func fetchTimetable(completion: @escaping (Bool) -> Void) {
        // Cancel any ongoing task before starting a new one
        fetchTask?.cancel()

        fetchTask = Task {
            let urlString = "\(APIConfig.baseURL)/live_bus_location_timetable?route_number=\(busRoute.lineId)&noc=\(busRoute.operatorNoc)&atco_code=\(atcoAreaCode)&latitude=\(userLatitude)&longitude=\(userLongitude)"

            guard let url = URL(string: urlString) else {
                DispatchQueue.main.async {
                    print("Invalid URL: \(urlString)")
                    completion(false)
                }
                return
            }

            print(urlString)

            do {
                let (data, _) = try await URLSession.shared.data(from: url)

                // Check if the task was cancelled before processing
                guard !Task.isCancelled else {
                    DispatchQueue.main.async {
                        print("Fetch cancelled.")
                        completion(false)
                    }
                    return
                }

                // Decode the fetched data into the expected model
                let decodedTimetable = try JSONDecoder().decode(LiveLocationTimetable.self, from: data)
                DispatchQueue.main.async {
                    self.liveLocationTimetable = decodedTimetable
                    print("Fetched timetable: \(decodedTimetable)")
                    print("Closest stop in fetched timetable: \(decodedTimetable.content.closestStops)")
                    completion(true)
                }
            } catch {
                // Handle errors and provide feedback
                if Task.isCancelled {
                    print("Fetch cancelled.")
                } else {
                    print("Error fetching timetable: \(error.localizedDescription)")
                }
                DispatchQueue.main.async {
                    completion(false)
                }
            }
        }
    }
    func cancelFetch() {
        fetchTask?.cancel()
    }
}
