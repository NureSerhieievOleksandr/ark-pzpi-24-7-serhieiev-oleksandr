#include <stdexcept>

namespace app::delivery {

enum class DeliveryType { kCourier, kPostal, kPickup };

double CalculateDeliveryCost(DeliveryType type, double distance_km) {
    switch (type) {
        case DeliveryType::kCourier:
            return 50.0 + distance_km * 10.0;
        case DeliveryType::kPostal:
            return 40.0;
        case DeliveryType::kPickup:
            return 0.0;
        default:
            throw std::invalid_argument("Unknown delivery type");
    }
}

}
