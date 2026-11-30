import Foundation
import SwiftUI
import MapKit

class LiveLocationViewModel: ObservableObject {
    @Published var selectedDirection: String? = nil
    @Published var offset: Int = 0
    @Published var vehicleAnnotations: [MKAnnotation] = []
    @Published var busStopAnnotations: [MKAnnotation] = [] // For bus stop annotations
    @Published var allAnnotations: [MKAnnotation] = [] // Combined annotations

    // User's current location
    @AppStorage("UserLatitude") var userLatitude: Double = 51.73546
    @AppStorage("UserLongitude") var userLongitude: Double = -0.31346
    @AppStorage("AtcoAreaCode") var atcoAreaCode: String = "210"

    @Published var busRoute: BusRoute
    @Published var liveLocationTimetable: LiveLocationTimetable? {
        didSet {
            if let firstDirection = liveLocationTimetable?.content.timetables.first?.direction {
                self.selectedDirection = firstDirection
                updateAnnotations(for: firstDirection)
            }
        }
    }

    init(busRoute: BusRoute, liveLocationTimetable: LiveLocationTimetable? = nil) {
        self.busRoute = busRoute
        self.liveLocationTimetable = liveLocationTimetable
        if let timetable = liveLocationTimetable {
            if let firstDirection = timetable.content.timetables.first?.direction {
                self.selectedDirection = firstDirection
                updateAnnotations(for: firstDirection)
            }
        }
    }

    private func updateAnnotations(for direction: String) {
        guard let timetable = liveLocationTimetable else { return }

        // Update bus annotations
        let vehicles = timetable.content.vehicleLocations
            .filter { $0.direction == direction }
            .flatMap { $0.vehicles }
        print("Found \(vehicles.count) vehicles for direction \(direction)")

        vehicleAnnotations = vehicles.map { vehicle -> MKPointAnnotation in
            let annotation = MKPointAnnotation()
            annotation.title = vehicle.destinationName
            annotation.subtitle = "Service Offset: \(vehicle.serviceOffset ?? 0)"
            annotation.coordinate = CLLocationCoordinate2D(latitude: vehicle.latitude, longitude: vehicle.longitude)
            return annotation
        }

        // Update bus stop annotations
        let busStops = timetable.content.busStops
        print("Found \(busStops.count) bus stops")

        busStopAnnotations = busStops.map { stop -> MKPointAnnotation in
            let annotation = MKPointAnnotation()
            annotation.title = stop.stopName
            annotation.subtitle = "Stop ID: \(stop.stopID)"
            annotation.coordinate = CLLocationCoordinate2D(latitude: stop.stopLatitude, longitude: stop.stopLongitude)
            return annotation
        }

        // Combine all annotations
        allAnnotations = vehicleAnnotations + busStopAnnotations
    }

    func selectDirection(_ direction: String) {
        selectedDirection = direction
        offset = 0 // Reset offset when a new direction is selected
        updateAnnotations(for: direction)
    }

    func updateTimetable(for direction: String) {
        // Handle filtering or updating UI based on bus direction
        print("Updating timetable for direction \(direction)")
    }

    // Handle offset changes (no API call, adjust filtering only)
    func adjustOffset(by value: Int) {
        offset += value
    }
}
