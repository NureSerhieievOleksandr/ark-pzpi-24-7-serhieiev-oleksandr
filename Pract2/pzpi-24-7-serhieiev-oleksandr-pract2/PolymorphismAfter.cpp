namespace app::delivery {

class IDeliveryStrategy {
public:
    virtual ~IDeliveryStrategy() = default;
    [[nodiscard]] virtual double CalculateCost() const noexcept = 0;
};

class CourierDelivery final : public IDeliveryStrategy {
public:
    static constexpr double kBaseFee = 50.0;
    static constexpr double kRatePerKm = 10.0;

    explicit CourierDelivery(double distance_km) noexcept : distance_km_(distance_km) {}

    [[nodiscard]] double CalculateCost() const noexcept override {
        return kBaseFee + distance_km_ * kRatePerKm;
    }

private:
    double distance_km_;
};

class PostalDelivery final : public IDeliveryStrategy {
public:
    static constexpr double kFlatRate = 40.0;

    [[nodiscard]] double CalculateCost() const noexcept override {
        return kFlatRate;
    }
};

class PickupDelivery final : public IDeliveryStrategy {
public:
    [[nodiscard]] double CalculateCost() const noexcept override {
        return 0.0;
    }
};
}  // namespace app::delivery
