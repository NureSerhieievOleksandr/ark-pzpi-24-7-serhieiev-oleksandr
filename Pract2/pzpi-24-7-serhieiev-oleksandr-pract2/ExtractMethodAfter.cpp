#include <iostream>
#include <stdexcept>
#include <vector>

namespace app::order {

struct OrderItem {
    double price;
    int quantity;
};

class OrderProcessor final {
public:
    static constexpr double kMaxDiscountPercent = 50.0;

    void ProcessOrder(const std::vector<OrderItem>& items, double discount_percent) const {
        ValidateCart(items);
        const double total = CalculateTotalPrice(items, discount_percent);
        SaveReceipt(total);
    }

private:
    void ValidateCart(const std::vector<OrderItem>& items) const {
        if (items.empty()) {
            throw std::invalid_argument("Cart cannot be empty");
        }
        for (const auto& item : items) {
            if (item.price < 0.0 || item.quantity <= 0) {
                throw std::invalid_argument("Invalid item parameters");
            }
        }
    }

    [[nodiscard]] double CalculateTotalPrice(const std::vector<OrderItem>& items,
                                             double discount_percent) const noexcept {
        double total = 0.0;
        for (const auto& item : items) {
            total += item.price * item.quantity;
        }
        if (discount_percent > 0.0 && discount_percent <= kMaxDiscountPercent) {
            total -= total * (discount_percent / 100.0);
        }
        return total;
    }

    void SaveReceipt(double total) const {
        std::cout << "Receipt saved. Total amount: " << total << '\n';
    }
};
}  // namespace app::order
