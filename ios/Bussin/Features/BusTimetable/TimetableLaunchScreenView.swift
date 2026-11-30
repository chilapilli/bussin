import SwiftUI
import MapKit

struct TimetableLaunchScreen: View {
    @StateObject private var viewModel: TimetableLaunchScreenViewModel

    init(busRoute: BusRoute) {
        @AppStorage("UserLatitude") var userLatitude = 0.0
        @AppStorage("UserLongitude") var userLongitude = 0.0
        @AppStorage("AtcoAreaCode") var atcoAreaCode = "210"

        _viewModel = StateObject(wrappedValue: TimetableLaunchScreenViewModel(busRoute: busRoute, userLatitude: userLatitude, userLongitude: userLongitude, atcoAreaCode: atcoAreaCode))
    }

    @State var isLoadingTimetable: Bool = true
    @State var navigateToTimetablePage: Bool = false
    @State var closestStop: Stop = Stop(stopID: "0000", stopLatitude: 0.0, stopLongitude: 0.0, stopName: "Unknown")

    var body: some View {

        NavigationStack{
            ZStack{
                ColorBackground(userLatitude: $viewModel.userLatitude, userLongitude: $viewModel.userLongitude)

                VStack{
                    Spacer()
                    ClosestStopBox(userLatitude: $viewModel.userLatitude, userLongitude: $viewModel.userLongitude, isLoadingTimetable: $isLoadingTimetable, lineId: viewModel.busRoute.lineId, closestStop: $closestStop)
                        .environmentObject(viewModel)
                        .padding()
                    GetTimetableButton(isLoadingTimetable: $isLoadingTimetable, navigateToTimetablePage: $navigateToTimetablePage)
                        .environmentObject(viewModel)

                }.padding()

            }
            .navigationBarBackButtonHidden()
            .navigationDestination(isPresented: $navigateToTimetablePage) {
                if let timetable = viewModel.liveLocationTimetable {
                    RouteDetailView(busRoute: viewModel.busRoute, liveLocationTimetable: timetable)
                } else{
                    ContentUnavailableView("Oops, there are no available timetables", systemImage: "cross.fill", description: Text("fix this later"))
                }
            }
        }
        .onAppear {
            fetchTimetable()
        }
        .onDisappear {
            print("Cancelling fetch timetable")
            DispatchQueue.main.async {
                viewModel.cancelFetch()
            }
        }
    }

    private func fetchTimetable() {
        isLoadingTimetable = true
        print("Fetching timetable")

        viewModel.fetchTimetable { success in
            DispatchQueue.main.async {
                isLoadingTimetable = !success
                if success {
                    updateClosestStop()
                }
            }
        }
    }

    private func updateClosestStop() {
        closestStop = viewModel.liveLocationTimetable?.content.closestStops.first ?? Stop(stopID: "0000", stopLatitude: 0.0, stopLongitude: 0.0, stopName: "Unknown")
        print("Updated closest stop: \(closestStop)")
    }
}



struct GetTimetableButton: View {
    @EnvironmentObject var viewModel: TimetableLaunchScreenViewModel
    @Binding var isLoadingTimetable: Bool
    @Binding var navigateToTimetablePage: Bool

    var body: some View {
        Button {
            print("todo- navigate to route page")
            navigateToTimetablePage = true
        } label: {
            UnevenRoundedRectangle(cornerRadii: .init(topLeading: 10, bottomLeading: 10, bottomTrailing: 10, topTrailing: 40))
                .fill(!isLoadingTimetable ? Color(#colorLiteral(red: 1, green: 0.7402703166, blue: 0.2597075701, alpha: 1)) : Color.gray.opacity(0.9))
                .frame(width: UIScreen.main.bounds.width * 0.9, height: 70)
                .overlay {
                    Text(!isLoadingTimetable ? ">>  Show Timetables  <<" : ">> Loading Timetable <<")
                        .font(Font.custom("LexendDeca-Light", size: 20))
                        .foregroundStyle(Color.white)
                }
                .shadow(radius: 10)
        }
        .disabled(isLoadingTimetable)
    }
}



struct ColorBackground: View {

    @Binding var userLatitude: Double
    @Binding var userLongitude: Double
    @State private var region = MKCoordinateRegion(center: CLLocationCoordinate2D(latitude: 51.7355, longitude: -0.3134), span: MKCoordinateSpan(latitudeDelta: 0.01, longitudeDelta: 0.01))
    @State private var userTrackingMode: MapUserTrackingMode = .follow

    var body: some View {
        ZStack {
            Color(#colorLiteral(red: 0.9594461322, green: 0.9555048347, blue: 0.9308832288, alpha: 1))
                .ignoresSafeArea()

            Map(coordinateRegion: $region,
                interactionModes: .all,
                showsUserLocation: true,
                userTrackingMode: $userTrackingMode)
            .opacity(0.4)
            .ignoresSafeArea()

            VStack{
                Spacer()
                RoundedRectangle(cornerRadius: 20)
                    .fill(Material.thinMaterial)
                    .frame(width: .infinity, height: 330)
                    .ignoresSafeArea()
            }

        }
        .onAppear {
            region.center = CLLocationCoordinate2D(latitude: userLatitude, longitude: userLongitude)
        }
    }
}


struct ClosestStopBox: View {

    @EnvironmentObject var busTimetableViewModel: TimetableLaunchScreenViewModel

    @Binding var userLatitude: Double
    @Binding var userLongitude: Double
    @Binding var isLoadingTimetable: Bool
    @State var lineId: String
    @Binding var closestStop: Stop
    @State private var animationOffset: CGFloat = -1.0

    var body: some View{
        RoundedRectangle(cornerRadius: 20.0)
            .fill(Color.white)
            .frame(width: UIScreen.main.bounds.width * 0.9, height: 200)
            .shadow(radius: 12)
            .overlay {
                VStack(alignment: .leading, spacing: 3.0) {
                    Text("Closest stop")
                        .font(.caption)
                        .foregroundColor(Color.black.opacity(0.6))
                        .padding(.horizontal, 30)


                    HStack(alignment: .center) {

                        if isLoadingTimetable {
                            RoundedRectangle(cornerRadius: 10)
                                .fill(Color.gray.opacity(0.3))
                                .frame(width: UIScreen.main.bounds.width * 0.45, height: 35)
                                .padding(.horizontal, 30)
                                .overlay(
                                    LinearGradient(
                                        gradient: Gradient(colors: [Color.gray.opacity(0.4), Color.gray.opacity(0.2), Color.gray.opacity(0.4)]),
                                        startPoint: .leading,
                                        endPoint: .trailing
                                    )
                                    .mask(
                                        RoundedRectangle(cornerRadius: 10)
                                            .fill(Color.white)
                                            .frame(width: UIScreen.main.bounds.width * 0.45, height: 35)
                                            .offset(x: animationOffset)
                                    )
                                )
                                .onAppear {
                                    withAnimation(Animation.linear(duration: 1.5).repeatForever(autoreverses: false)) {
                                        animationOffset = UIScreen.main.bounds.width * 0.45
                                    }
                                }
                        } else{
                            Text(closestStop.stopName)
                                .font(.title2)
                                .lineLimit(3)
                                .fontWeight(.bold)
                                .frame(maxWidth: UIScreen.main.bounds.width * 0.4, alignment: .leading)
                                .padding(.horizontal, 30)
                        }
                        Spacer()

                        Circle()
                            .fill(Color.red)
                            .frame(width: 40, height: 40)
                            .overlay {
                                Image(systemName: "bus")
                                    .font(.subheadline)
                                    .foregroundColor(.white)
                            }
                            .padding(.trailing, 40)
                    }

                    HStack {
                        GetDirectionsButton(userLatitude: $userLatitude,
                                            userLongitude: $userLongitude,
                                            stopLatitude: closestStop.stopLatitude,
                                            stopLongitude: closestStop.stopLongitude)
                        .padding(.leading, 25)
                        .padding(.vertical, 8)


                        LineNumberIndicator(lineId: lineId)
                            .padding(.trailing, 8)
                            .padding(.vertical, 8)
                    }
                }
            }
    }
}


struct GetDirectionsButton: View {

    @Binding var userLatitude: Double
    @Binding var userLongitude: Double
    @State var stopLatitude: Double
    @State var stopLongitude: Double
    @State private var minutesOfWalk: Int = 2
    @State private var showingError = false

    var body: some View {
        Button {
            getWalkingTime()
            openAppleMaps()
        } label: {
            RoundedRectangle(cornerRadius: 20)
                .fill(Color.blue)
                .frame(width: 180, height: 40)
                .overlay {
                    Text(showingError ? "\(minutesOfWalk) Minutes Walk" : "Get Directions")
                        .fontWeight(.bold)
                        .foregroundStyle(Color.white)
                }
        }
    }

    private func getWalkingTime() {
        // Create source and destination placemarks
        let sourcePlacemark = MKPlacemark(coordinate: CLLocationCoordinate2D(latitude: userLatitude, longitude: userLongitude))
        let destinationPlacemark = MKPlacemark(coordinate: CLLocationCoordinate2D(latitude: stopLatitude, longitude: stopLongitude))

        // Create a directions request
        let request = MKDirections.Request()
        request.source = MKMapItem(placemark: sourcePlacemark)
        request.destination = MKMapItem(placemark: destinationPlacemark)
        request.transportType = .walking

        // Calculate directions
        let directions = MKDirections(request: request)
        directions.calculate { response, error in
            if let error = error {
                print("Error calculating directions: \(error.localizedDescription)")
                self.showingError = true
                return
            }

            if let route = response?.routes.first {
                // Convert the expected travel time from seconds to minutes
                self.minutesOfWalk = Int(route.expectedTravelTime / 60)
            } else {
                self.showingError = true
            }
        }
    }

    private func openAppleMaps() {
        let destinationCoordinate = CLLocationCoordinate2D(latitude: stopLatitude, longitude: stopLongitude)
        let mapItem = MKMapItem(placemark: MKPlacemark(coordinate: destinationCoordinate))
        mapItem.name = "Destination"

        // Open Apple Maps with walking directions
        mapItem.openInMaps(launchOptions: [MKLaunchOptionsDirectionsModeKey: MKLaunchOptionsDirectionsModeWalking])
    }
}



    struct LineNumberIndicator: View {

        @State var lineId: String
        var body: some View {
            RoundedRectangle(cornerRadius: 20)
                .fill(Color.purple)
                .frame(width: 110, height: 40)
                .overlay {
                    Text("\(lineId)")
                        .fontWeight(.bold)
                        .foregroundStyle(Color.white)
                }
        }

    }


#Preview {
    TimetableLaunchScreen(busRoute: BusRoute(lineId: "84", operatorName: "Sullivan", operatorNoc: "SULV"))
}
