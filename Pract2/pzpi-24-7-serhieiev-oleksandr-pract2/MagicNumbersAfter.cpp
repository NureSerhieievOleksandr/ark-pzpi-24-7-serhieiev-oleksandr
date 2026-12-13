namespace app::payroll {

class PayrollCalculator final {
public:
    static constexpr int kMinEmploymentAge = 18;
    static constexpr int kStandardWorkWeekHours = 40;
    static constexpr double kOvertimeMultiplier = 1.5;

    [[nodiscard]] double CalculateWeeklySalary(int age, int hours_worked,
                                               double hourly_rate) const noexcept {
        if (age < kMinEmploymentAge) {
            return 0.0;
        }
        if (hours_worked > kStandardWorkWeekHours) {
            const int overtime_hours = hours_worked - kStandardWorkWeekHours;
            return (kStandardWorkWeekHours * hourly_rate) +
                   (overtime_hours * hourly_rate * kOvertimeMultiplier);
        }
        return hours_worked * hourly_rate;
    }
};

}
