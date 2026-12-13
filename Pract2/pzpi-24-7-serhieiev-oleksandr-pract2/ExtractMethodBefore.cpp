#include <iostream>
#include <stdexcept>
#include <vector>

namespace app::order {

struct OrderItem {
    double price;
    int quantity;
};

void ProcessOrder(const std::vector<OrderItem>& items, double discount_percent) {
    if (items.empty()) {
        throw std::invalid_argument("Cart cannot be empty");
    }
    for (const auto& item : items) {
        if (item.price < 0.0 || item.quantity <= 0) {
            throw std::invalid_argument("Invalid item parameters");
        }
    }

    double total = 0.0;
    for (const auto& item : items) {
        total += item.price * item.quantity;
    }
    if (discount_percent > 0.0 && discount_percent <= 50.0) {
        total -= total * (discount_percent / 100.0);
    }

    std::cout << "Receipt saved. Total amount: " << total << '\n';
}

}
