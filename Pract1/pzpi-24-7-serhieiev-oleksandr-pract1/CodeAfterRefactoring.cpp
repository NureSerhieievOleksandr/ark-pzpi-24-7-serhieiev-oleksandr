#include <cstddef>
#include <optional>
#include <stdexcept>
#include <vector>
namespace app::service {
class UserManager final {
public:
    static constexpr std::size_t kMaxUsers = 100;
    UserManager() {
        user_ids_.reserve(kMaxUsers);
    }
    void AddUser(int user_id) {
        if (user_ids_.size() >= kMaxUsers) {
            throw std::overflow_error("Maximum user capacity reached");
        }
        user_ids_.push_back(user_id);
    }
    [[nodiscard]] std::optional<int> FindUserByIndex(std::size_t index) const noexcept {
        if (index >= user_ids_.size()) {
            return std::nullopt;
        }
        return user_ids_[index];
    }
private:
    std::vector<int> user_ids_;
};
}
