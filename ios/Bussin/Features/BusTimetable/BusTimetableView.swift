import SwiftUI
import MapKit

struct RouteDetailView: View {
    @StateObject private var viewModel: LiveLocationViewModel
    @State private var showAllStops: Bool = false

    init(busRoute: BusRoute, liveLocationTimetable: LiveLocationTimetable) {
        _viewModel = StateObject(wrappedValue: LiveLocationViewModel(busRoute: busRoute, liveLocationTimetable: liveLocationTimetable))
    }

    var body: some View {
        NavigationStack {
            ZStack {
                Color(#colorLiteral(red: 0.6423247457, green: 0.5249690413, blue: 0.4352796674, alpha: 1))
                    .ignoresSafeArea()


                ZStack {
                    VStack(spacing: 15) {

                        RouteDetailCard(viewModel: viewModel)

                        // MARK: - MapView with Annotations
                        MapViewWithBusAnnotations(viewModel: viewModel)
                            .padding()

                        // MARK: - Direction Toggle Buttons
                        if let timetable = viewModel.liveLocationTimetable {
                            let directions = Array(Set(timetable.content.timetables.map { $0.direction }))

                            ScrollView(.horizontal, showsIndicators: false) {
                                HStack(spacing: 8) {
                                    ForEach(directions, id: \.self) { direction in
                                        DirectionToggleButton(direction: direction, buttonWidth: UIScreen.main.bounds.width / CGFloat(max(directions.count, 1)) - 16, viewModel: viewModel)
                                    }
                                }
                                .padding(.horizontal)
                            }

                            // MARK: - Timetable ScrollView
                            if let selectedDirection = viewModel.selectedDirection {
                                TimetableScrollView(selectedDirection: selectedDirection, viewModel: viewModel, showAllStops: $showAllStops)
                            }
                        }
                    }
                }
                .navigationBarBackButtonHidden(true)

                ZStack {
                    VStack{
                        HStack(content: {
                            BackButton()
                                .frame(width: 80, height: 80)
                                .padding()
                            Spacer()
                        })
                        Spacer()
                    }
                }
            }
        }
    }
}


struct TimetableScrollView: View {
    var selectedDirection: String?
    @ObservedObject var viewModel: LiveLocationViewModel
    @Binding var showAllStops: Bool

    private let itemWidth: CGFloat = UIScreen.main.bounds.width * 0.8
    private let itemSpacing: CGFloat = 16

    var body: some View {
        if let selectedDirection = selectedDirection {
            ScrollViewReader { proxy in
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack(spacing: itemSpacing) {
                        if let timetable = viewModel.liveLocationTimetable?.content.timetables.first(where: { $0.direction == selectedDirection }) {
                            ForEach(timetable.services, id: \.serviceArrivalTime) { service in
                                GeometryReader { geometry in
                                    ServiceDetailView(service: service, busStops: viewModel.liveLocationTimetable?.content.busStops ?? [], showAllStops: showAllStops, viewModel: viewModel)
                                        .scaleEffect(scaleFactor(for: geometry.frame(in: .global).midX))
                                        .animation(.easeInOut, value: geometry.frame(in: .global).midX)
                                        .frame(width: itemWidth)
                                        .id(service.serviceArrivalTime) // Assign a unique ID for scroll targeting
                                }
                                .frame(width: itemWidth)
                            }
                        }
                    }
                    .padding(.horizontal, (UIScreen.main.bounds.width - itemWidth) / 2)
                }
                .scrollTargetLayout(isEnabled: true)
                .scrollTargetBehavior(.viewAligned)
                .ignoresSafeArea()
                .onAppear {
                    // Scroll to the target service when the view appears
                    scrollToDefaultService(proxy: proxy, selectedDirection: selectedDirection)
                }
            }
        }
    }

    private func scrollToDefaultService(proxy: ScrollViewProxy, selectedDirection: String) {
        // Find the target service
        if let targetService = viewModel.liveLocationTimetable?.content.timetables.first(where: { $0.direction == selectedDirection })?.services.first(where: { $0.serviceOffset == 1 }) {
            // Scroll to the target service's unique ID
            proxy.scrollTo(targetService.serviceArrivalTime, anchor: .center)
        }
    }

    private func scaleFactor(for centerX: CGFloat) -> CGFloat {
        // Adjust the scale factor based on the item's position
        let screenWidth = UIScreen.main.bounds.width
        let midScreen = screenWidth / 2
        let distance = abs(centerX - midScreen)
        let maxDistance = screenWidth / 2
        let scale = max(0.8, 1 - (distance / maxDistance) * 0.2)
        return scale
    }
}



struct MajorStopsToggle: View {
    @Binding var showAllStops: Bool

    var body: some View {
        HStack {
            Text("All Stops")
                .font(.headline)
                .foregroundStyle(Color.white)

            Spacer()

            Toggle("", isOn: $showAllStops)
                .toggleStyle(SwitchToggleStyle(tint: Color(#colorLiteral(red: 0.858, green: 0.811, blue: 0.978, alpha: 1))))
        }
        .padding(.vertical, 8)
        .padding(.horizontal, 10)
        .background(Color.blue.opacity(0.1))
        .cornerRadius(8)
        .frame(height: 44)
    }
}

struct ServiceDetailView: View {
    let service: Service
    let busStops: [Stop]
    @State var showAllStops: Bool = false
    @ObservedObject var viewModel: LiveLocationViewModel

    var body: some View {
        VStack(alignment: .center, spacing: 8) {
            HStack {
                Text("Arrival: \(service.serviceArrivalTime)")
                    .font(.headline)
                    .foregroundStyle(Color.white)
                    .padding(.vertical, 8)
                    .padding(.horizontal, 10)
                    .background(Color.blue.opacity(0.1))
                    .cornerRadius(8)

                Spacer()

                MajorStopsToggle(showAllStops: $showAllStops)
                    .frame(height: 44)
            }
            .padding(.horizontal)

            ScrollViewReader { proxy in
                ScrollView(.vertical, showsIndicators: false) {
                    VStack(alignment: .leading, spacing: 10) {
                        ForEach(filteredStops, id: \.stopPointID) { stop in
                            HStack(alignment: .center, spacing: 16) {
                                // Stop Name
                                let stopName = busStops.first(where: { $0.stopID == stop.stopPointID })?.stopName ?? "Unknown Stop"


                                VStack{
                                    Text(stopName)
                                        .font(Font.custom("LexendDeca-SemiBold", size: 18))
                                        .bold()
                                        .foregroundColor(.black)
                                        .lineLimit(2)
                                        .frame(maxWidth: .infinity, alignment: .leading)

                                    if viewModel.liveLocationTimetable?.content.closestStops.first?.stopID == stop.stopPointID {

                                        Text("Closest Stop")
                                            .font(.caption)
                                            .foregroundStyle(Color.blue)
                                    }
                                }
                                Spacer()

                                VStack {
                                    Text(stop.arrivalTime)
                                        .font(.largeTitle)
                                        .foregroundColor(.blue)
                                        .frame(alignment: .trailing)

                                    if stop.majorStop {
                                        Text("Major")
                                            .font(.caption)
                                            .foregroundColor(.red)
                                    }
                                }
                                .padding()
                            }
                            .frame(width: UIScreen.main.bounds.width * 0.8, height: 60, alignment: .leading)
                            .padding()
                            .background(Color(#colorLiteral(red: 0.95, green: 0.95, blue: 0.95, alpha: 1)))
                            .cornerRadius(8)
                            .shadow(radius: 1)
                            .id(stop.stopPointID) // Assign an ID for scroll targeting
                        }
                    }
                    .padding(.horizontal)
                }
                .onAppear {
                    print("calling closest stop info")
                    scrollToClosestStop(proxy: proxy)
                }
            }
        }
    }

    private var filteredStops: [ServiceStop] {
        if showAllStops {
            return service.serviceStops
        } else {
            return service.serviceStops.filter { $0.majorStop }
        }
    }

    private func scrollToClosestStop(proxy: ScrollViewProxy) {
        // Find the closest stop ID
        if let closestStopID = viewModel.liveLocationTimetable?.content.closestStops.first?.stopID {
            print("Closest Stop ID = \(closestStopID)")
            print("Scrolling to closest stop")
            // Scroll to the closest stop's unique ID
            proxy.scrollTo(closestStopID, anchor: .center)
        }
    }
}




struct MapView: UIViewRepresentable {
    @Binding var annotations: [MKAnnotation]
    var userLatitude: Double
    var userLongitude: Double

    func makeUIView(context: Context) -> MKMapView {
        let mapView = MKMapView()
        mapView.delegate = context.coordinator
        return mapView
    }

    func updateUIView(_ mapView: MKMapView, context: Context) {
        print("Updating map view with annotations: \(annotations)")
        mapView.removeAnnotations(mapView.annotations)
        mapView.addAnnotations(annotations)
        mapView.removeOverlays(mapView.overlays)

        // polylines
        let coordinates = annotations.map { $0.coordinate }
        if coordinates.count > 1 {
                let polyline = MKPolyline(coordinates: coordinates, count: coordinates.count)
                mapView.addOverlay(polyline)
            }

        // Centering map to user's current location
        let center = CLLocationCoordinate2D(latitude: userLatitude, longitude: userLongitude)
        let region = MKCoordinateRegion(center: center, span: MKCoordinateSpan(latitudeDelta: 0.1, longitudeDelta: 0.1))
        mapView.setRegion(region, animated: true)
    }

    func makeCoordinator() -> Coordinator {
        return Coordinator()
    }

    class Coordinator: NSObject, MKMapViewDelegate {


        func mapView(_ mapView: MKMapView, viewFor annotation: MKAnnotation) -> MKAnnotationView? {
            let identifier = "BusAnnotation"
            var annotationView = mapView.dequeueReusableAnnotationView(withIdentifier: identifier)

            if annotationView == nil {
                annotationView = MKMarkerAnnotationView(annotation: annotation, reuseIdentifier: identifier)
                annotationView?.canShowCallout = true
            } else {
                annotationView?.annotation = annotation
            }

            return annotationView
        }

        // Render polylines on map
        func mapView(_ mapView: MKMapView, rendererFor overlay: MKOverlay) -> MKOverlayRenderer {
            if let polyline = overlay as? MKPolyline {
                let renderer = MKPolylineRenderer(polyline: polyline)
                renderer.strokeColor = .blue
                renderer.lineWidth = 2
                return renderer
            }
            return MKOverlayRenderer(overlay: overlay)
        }
    }
}

struct MapViewWithBusAnnotations: View {
    @ObservedObject var viewModel: LiveLocationViewModel

    var body: some View {
        MapView(annotations: $viewModel.allAnnotations, userLatitude: viewModel.userLatitude, userLongitude: viewModel.userLongitude)
            .frame(height: 300)
            .background(
                RoundedRectangle(cornerRadius: 20)
                    .shadow(radius: 100)
            )
            .clipShape(RoundedRectangle(cornerRadius: 20))
    }
}


struct DirectionToggleButton: View {
    var direction: String
    var buttonWidth: CGFloat
    @ObservedObject var viewModel: LiveLocationViewModel

    var body: some View {
        Button(action: {
            print("Selected direction \(direction)")
            viewModel.selectDirection(direction)
        }) {
            Text(direction)
                .font(.system(size: 18, weight: .semibold))
                .frame(width: buttonWidth, height: 30)
                .padding(.vertical, 8)
                .background(viewModel.selectedDirection == direction ? Color(#colorLiteral(red: 0.858, green: 0.811, blue: 0.978, alpha: 1)) : Color(#colorLiteral(red: 0.858, green: 0.811, blue: 0.978, alpha: 0.5)))
                .foregroundColor(viewModel.selectedDirection == direction ? .black : .white)
                .cornerRadius(16)
                .shadow(color: Color.black.opacity(0.15), radius: 4, x: 0, y: 2)
                .padding(.horizontal, 4)
        }
        .buttonStyle(PlainButtonStyle())
    }
}

struct DateTimePickerButton: View {
    @State private var showDatePicker = false
    @State private var selectedDate = Date()

    let dateRange: ClosedRange<Date> = {
        let calendar = Calendar.current
        let now = Date()
        let startDate = calendar.date(byAdding: .year, value: -1, to: now)!
        let endDate = calendar.date(byAdding: .year, value: 1, to: now)!
        return startDate...endDate
    }()

    var body: some View {
        ZStack {
            // Main button that shows the current date and time
            Button(action: {
                showDatePicker.toggle()
            }) {
                Text(formattedDate(selectedDate))
                    .font(.system(size: 18, weight: .semibold))
                    .frame(width: UIScreen.main.bounds.width * 0.9, height: 60)
                    .background(Color(#colorLiteral(red: 0.984960258, green: 0.9621645808, blue: 0.937189281, alpha: 1)))
                    .foregroundColor(.black)
                    .cornerRadius(18)
                    .padding(.vertical, 10)
            }

            // Overlay the date and time picker directly above other content when toggled
            if showDatePicker {
                Color.black.opacity(0.4)
                    .ignoresSafeArea()
                    .onTapGesture {
                        showDatePicker = false
                    }

                VStack {
                    DatePicker(
                        "Select Service Time",
                        selection: $selectedDate,
                        in: dateRange,
                        displayedComponents: [.date, .hourAndMinute]
                    )
                    .datePickerStyle(GraphicalDatePickerStyle())
                    .background(Color.white)
                    .cornerRadius(18)
                    .shadow(radius: 5)
                    .padding()

                    // Done button to confirm date and time selection
                    Button("Done") {
                        showDatePicker = false
                        printFormattedDate(selectedDate)
                    }
                    .padding(.vertical, 10)
                    .padding(.horizontal, 20)
                    .background(Color(#colorLiteral(red: 0.984960258, green: 0.9621645808, blue: 0.937189281, alpha: 1)))
                    .foregroundColor(.white)
                    .cornerRadius(8)
                }
                .frame(maxWidth: UIScreen.main.bounds.width * 0.9)
                .background(Color.white)
                .cornerRadius(8)
                .shadow(radius: 5)
                .zIndex(2)
            }
        }
    }

    // Helper function to format the date and time for display on the button
    private func formattedDate(_ date: Date) -> String {
        var outString: String = ""
        let formatter = DateFormatter()
        formatter.dateStyle = .medium
        formatter.timeStyle = .short
        outString = formatter.string(from: date)
        outString = "Services for \(outString)"
        return outString
    }

    // Helper function to print the selected date and time in the required format
    private func printFormattedDate(_ date: Date) {
        let isoFormatter = ISO8601DateFormatter()
        isoFormatter.timeZone = TimeZone(secondsFromGMT: 0)
        isoFormatter.formatOptions = [.withInternetDateTime, .withColonSeparatorInTime, .withTimeZone]
        let formattedString = isoFormatter.string(from: date)
        print(formattedString)
    }
}

struct BackButton: View{

    @Environment(\.presentationMode) var presentationMode

    var body: some View {

        Image(systemName: "x.circle.fill")
            .symbolVariant(.circle.fill)
            .foregroundStyle(.white, .red)
            .onTapGesture {
                self.presentationMode.wrappedValue.dismiss()
            }
    }
}

struct RouteDetailCard: View {
    @State private var originName: String = "Unknown"
    @State private var destinationName: String = "Unknown"
    @ObservedObject var viewModel: LiveLocationViewModel

    var body: some View {
        RoundedRectangle(cornerRadius: 20)
            .fill(Color(#colorLiteral(red: 0.9371128082, green: 0.8925911784, blue: 0.8761407733, alpha: 1)))
            .frame(width: UIScreen.main.bounds.width - 40, height: 145)
            .shadow(color: Color.black.opacity(0.2), radius: 10, x: 0, y: 5)
            .padding(.horizontal)
            .overlay {
                VStack(spacing: 12) {
                    // Line ID and Operator Name
                    Text("\(viewModel.busRoute.lineId) - \(viewModel.busRoute.operatorName)")
                        .font(.title2)
                        .fontWeight(.bold)
                        .foregroundStyle(Color.black)
                        .padding(.horizontal)
                        .lineLimit(1)
                        .truncationMode(.tail)

                    Divider()
                        .background(Color.black.opacity(0.5))
                        .padding(.horizontal)

                    HStack {
                        Text(originName)
                            .font(.headline)
                            .foregroundStyle(Color.black)
                            .lineLimit(2)
                            .multilineTextAlignment(.trailing)
                            .frame(maxWidth: .infinity, alignment: .trailing)

                        Image(systemName: "arrow.left.arrow.right")
                            .foregroundStyle(Color(#colorLiteral(red: 0.03389246017, green: 0.07239221781, blue: 0.1905144453, alpha: 1)))
                            .frame(width: 30, height: 30)

                        Text(destinationName)
                            .font(.headline)
                            .foregroundStyle(Color.black)
                            .lineLimit(2)
                            .multilineTextAlignment(.leading)
                            .frame(maxWidth: .infinity, alignment: .leading)
                    }
                    .padding(.horizontal)

                }
                .padding()
            }
            .onAppear {
                getOriginDestination()
            }
    }

    private func getOriginDestination() {
        guard let timetable = viewModel.liveLocationTimetable?.content.timetables.first,
              let service = timetable.services.first else {
            // Set defaults if data is unavailable
            originName = "Unknown Origin"
            destinationName = "Unknown Destination"
            return
        }

        // Map stopPointID to stopName using busStops
        let stopNameMapping = Dictionary(uniqueKeysWithValues: viewModel.liveLocationTimetable?.content.busStops.map { ($0.stopID, $0.stopName) } ?? [])

        // Fetch origin and destination names
        if let firstStopID = service.serviceStops.first?.stopPointID,
           let lastStopID = service.serviceStops.last?.stopPointID {
            originName = stopNameMapping[firstStopID] ?? "Unknown Origin"
            destinationName = stopNameMapping[lastStopID] ?? "Unknown Destination"
        } else {
            originName = "Unknown Origin"
            destinationName = "Unknown Destination"
        }
    }
}

#Preview {
    // RouteDetailView needs a LiveLocationTimetable fetched from the backend, so only the back button is previewed here
    BackButton()
}
