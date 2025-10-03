#include <iostream>
#include <string>
#include <vector>

// Forward declaration for the function defined in auxi.cpp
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
    std::cout << "This is the hidden_function from main.cpp" << std::endl;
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

// --- Definitions that must exist in only ONE file ---
int SYM_Derived::SYM_s_counter = 66;

// NEW: A global instance to force vtable/RTTI emission in main.o
SYM_Derived g_SYM_derived_instance_main;

// ============================================================================
// 4. Templates (Functions and Classes) (prefixed with SYM_)
// ============================================================================
namespace SYM_MyTemplates
{
    template <typename T>
    T SYM_add(T a, T b) { return a + b; }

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
    void SYM_Container<T>::SYM_add_item(T item) { items.push_back(item); }

    template <typename T>
    int SYM_Container<T>::SYM_get_size() { return items.size(); }
}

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
    std::cout << "--- Running code from main.cpp executable ---" << std::endl;

    // Use functions/globals defined in this file
    SYM_c_style_function();
    SYM_simple_cpp_function(10);

    // NEW: Use the global object to ensure it's not optimized away.
    std::cout << "Using global object from main: ";
    g_SYM_derived_instance_main.SYM_speak();

    // Call the function from our library
    SYM_run_auxi_code();

    // Check if the library modified our global variable
    std::cout << "Global after library call: " << SYM_g_uninitialized_global << std::endl;

    // Call the weak function to see which one the linker chose
    std::cout << "Calling weak function from main: ";
    SYM_weak_function();

    SYM_hidden_function();
    int inline_val = SYM_inline_function();

    // Use prefixed classes
    SYM_Base *b = new SYM_Derived();
    b->SYM_speak();
    b->SYM_non_virtual_method();
    delete b;
    std::cout << "Derived instances active: " << SYM_Derived::SYM_s_counter << std::endl;

    // Use prefixed template instantiations
    int sum_int = SYM_MyTemplates::SYM_add(5, 7);
    float sum_float = SYM_MyTemplates::SYM_add(3.14f, 2.71f);
    std::cout << "Template add<int>(5, 7) = " << sum_int << std::endl;
    std::cout << "Template add<float>(...) = " << sum_float << std::endl;

    SYM_MyTemplates::SYM_Container<int> int_container;
    int_container.SYM_add_item(1);
    std::cout << "Int container size: " << int_container.SYM_get_size() << std::endl;

    SYM_MyTemplates::SYM_Container<std::string> string_container;
    string_container.SYM_add_item("test");
    std::cout << "String container size: " << string_container.SYM_get_size() << std::endl;

    std::cout << "Main program finished." << std::endl;
    std::cout << "--- Finished code from main.cpp ---\n"
              << std::endl;
    return 0;
}
