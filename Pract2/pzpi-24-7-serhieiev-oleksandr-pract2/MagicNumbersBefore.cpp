namespace app::payroll {

double CalculateWeeklySalary(int age, int hours_worked, double hourly_rate) {
    if (age < 18) {
        return 0.0;
    }
    if (hours_worked > 40) {
        int overtime = hours_worked - 40;
        return (40 * hourly_rate) + (overtime * hourly_rate * 1.5);
    }
    return hours_worked * hourly_rate;
}

}
