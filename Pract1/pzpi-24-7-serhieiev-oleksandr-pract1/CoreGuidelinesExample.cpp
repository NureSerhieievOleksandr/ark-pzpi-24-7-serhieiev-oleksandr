#include <stdexcept>
namespace app::service {
class PriceCalculator final {
public:
    static constexpr int kMaxDiscountPercent = 50;
    [[nodiscard]] double ApplyDiscount(double price, int discount_percent) const {
        if (price < 0.0) {
            throw std::invalid_argument("Price cannot be negative");
        }
        if (discount_percent < 0 || discount_percent > kMaxDiscountPercent) {
            throw std::invalid_argument("Invalid discount percentage");
        }
        return price * (100 - discount_percent) / 100.0;
    }
};
}
