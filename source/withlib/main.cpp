#include <iostream>
#include <string>
#include <vector>

// Add a forward declaration for the function defined in auxi.cpp
void SYM_run_auxi_code();

// ============================================================================
// 1. Global Variables (prefixed with SYM_)
// ============================================================================

int SYM_g_initialized_global = 42;
int SYM_g_uninitialized_global;
const char *SYM_g_const_string = "Hello from main.cpp!";
static int SYM_g_internal_static = 100;

// ============================================================================
// 2. Functions with Different Linkages (prefixed with SYM_)
// ============================================================================

void SYM_c_style_function()
{
    std::cout << "C-style function called." << std::endl;
}

void SYM_simple_cpp_function(int a)
{
    SYM_g_uninitialized_global = a;
    std::cout << "Simple C++ function called with: " << a << std::endl;
}

inline int SYM_inline_function()
{
    return 5;
}

static void SYM_internal_static_function()
{
    std::cout << "Internal static function from main.cpp." << std::endl;
}

__attribute__((weak)) void SYM_weak_function()
{
    std::cout << "Main executable's (weak) implementation of SYM_weak_function." << std::endl;
}

__attribute__((visibility("hidden"))) void SYM_hidden_function()
{
    std::cout << "This is the hidden_function from main.cpp." << std::endl;
}

// ============================================================================
// 3. Classes and Virtual Functions (prefixed with SYM_)
// ============================================================================

class SYM_Base
{
public:
    SYM_Base() { std::cout << "Base constructor." << std::endl; }
    virtual ~SYM_Base() { std::cout << "Base destructor." << std::endl; }

    virtual void SYM_speak()
    {
        std::cout << "Base speaks." << std::endl;
    }

    void SYM_non_virtual_method()
    {
        std::cout << "Base non-virtual method." << std::endl;
    }
};

class SYM_Derived : public SYM_Base
{
public:
    static int SYM_s_counter;

    SYM_Derived() { SYM_s_counter++; }
    ~SYM_Derived() { SYM_s_counter--; }

    void SYM_speak() override
    {
        std::cout << "Derived speaks." << std::endl;
    }
};

// The one definition of the static member.
int SYM_Derived::SYM_s_counter = 0;

// ============================================================================
// 4. Templates (Functions and Classes) (prefixed with SYM_)
// ============================================================================
namespace SYM_MyTemplates
{

    template <typename T>
    T SYM_add(T a, T b)
    {
        return a + b;
    }

    template <typename T>
    class SYM_Container
    {
    public:
        void SYM_add_item(T item);
        int SYM_get_size();

    private:
        std::vector<T> items;
    };

    template <typename T>
    void SYM_Container<T>::SYM_add_item(T item)
    {
        items.push_back(item);
    }

    template <typename T>
    int SYM_Container<T>::SYM_get_size()
    {
        return items.size();
    }

} // namespace SYM_MyTemplates

// --- Explicit Template Instantiations (with SYM_ prefix) ---
template int SYM_MyTemplates::SYM_add<int>(int, int);
template float SYM_MyTemplates::SYM_add<float>(float, float);
template class SYM_MyTemplates::SYM_Container<int>;
template class SYM_MyTemplates::SYM_Container<std::string>;

// ============================================================================
// main() - Entry Point
// ============================================================================
int main()
{
    std::cout << "Starting main program..." << std::endl;

    SYM_c_style_function();
    SYM_simple_cpp_function(10);
    std::cout << "Global after simple_cpp_function: " << SYM_g_uninitialized_global << std::endl;

    // Call the function from our library
    SYM_run_auxi_code();

    // Check if the library modified our global variable
    std::cout << "Global after library call: " << SYM_g_uninitialized_global << std::endl;

    // Call the weak function again to see which one the linker chose
    std::cout << "Calling weak function from main: ";
    SYM_weak_function();

    std::cout << "\nMain program finished." << std::endl;

    return 0;
}
