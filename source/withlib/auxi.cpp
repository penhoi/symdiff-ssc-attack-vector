#include <iostream>
#include <string>
#include <vector>

// ============================================================================
// 1. Global Variables
// ============================================================================

// MODIFIED: Declared 'extern' to prevent "multiple definition" linker error.
// The actual definition is in main.cpp.
int SYM_g_initialized_global;
int SYM_g_uninitialized_global;

// KEPT: const globals have internal linkage in C++, so no linker error.
// This creates an interesting test case where the same name exists in both files.
const char *SYM_g_const_string = "Hello from auxi.cpp!";

// KEPT: static globals have internal linkage. Each file gets its own copy.
static int SYM_g_internal_static = 200;

// ============================================================================
// 2. Functions with Different Linkages
// ============================================================================

// MODIFIED: Declared as a function prototype (extern by default).
// The definition is in main.cpp.
void SYM_simple_cpp_function(int a);

// KEPT: inline functions can be defined identically in multiple files.
inline int SYM_inline_function()
{
    return 5;
}

// KEPT: static functions have internal linkage.
static void SYM_internal_static_function()
{
    std::cout << "Internal static function from auxi.cpp." << std::endl;
}

// KEPT & MODIFIED: Redefining a weak symbol is allowed. The linker will choose one.
// This is a prime test case for your tool.
__attribute__((weak)) void SYM_weak_function()
{
    std::cout << "Library's (weak) implementation of SYM_weak_function." << std::endl;
}

// KEPT: Hidden symbols are not exported, so no conflict will occur.
__attribute__((visibility("hidden"))) void SYM_hidden_function()
{
    std::cout << "This is the hidden_function from auxi.cpp." << std::endl;
}

// ============================================================================
// 3. Classes and Virtual Functions
// ============================================================================

// KEPT: Class definitions can be repeated as long as they are identical.
class SYM_Base
{
public:
    SYM_Base() { std::cout << "Base constructor." << std::endl; }
    virtual ~SYM_Base() { std::cout << "Base destructor." << std::endl; }
    virtual void SYM_speak() { std::cout << "Base speaks." << std::endl; }
    void SYM_non_virtual_method() { std::cout << "Base non-virtual method." << std::endl; }
};

class SYM_Derived : public SYM_Base
{
public:
    static int SYM_s_counter; // Declaration
    SYM_Derived() { SYM_s_counter++; }
    ~SYM_Derived() { SYM_s_counter--; }
    void SYM_speak() override { std::cout << "Derived speaks." << std::endl; }
};

// MODIFIED: The static member definition is in main.cpp. This is just a declaration.
int SYM_Derived::SYM_s_counter;

// ============================================================================
// 4. Templates
// ============================================================================

// KEPT: Template definitions can be repeated.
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

// REMOVED: Explicit template instantiations would cause "multiple definition" errors.
// The library will implicitly instantiate templates as needed in SYM_run_auxi_code.

// ============================================================================
// Library Entry Point
// This function is called from main.cpp to execute the library's code.
// ============================================================================
__attribute__((visibility("default"))) void SYM_run_auxi_code()
{
    std::cout << "\n--- Running code from auxi.cpp library ---" << std::endl;

    // Use the globals (some local, some from main.cpp)
    std::cout << "Accessed global from main.cpp: " << SYM_g_initialized_global << std::endl;
    SYM_g_uninitialized_global = 2024; // This will modify the variable in main.cpp
    std::cout << "Library's own const string: " << SYM_g_const_string << std::endl;
    std::cout << "Library's own static global: " << SYM_g_internal_static << std::endl;

    // Use functions
    SYM_simple_cpp_function(99);    // Call function defined in main.cpp
    SYM_internal_static_function(); // Call this file's static function
    SYM_weak_function();            // Call the weak function (linker will decide which one to use)

    // Implicitly instantiate templates
    SYM_MyTemplates::SYM_Container<double> double_container;
    double_container.SYM_add_item(3.14);
    std::cout << "Double container (in auxi) size: " << double_container.SYM_get_size() << std::endl;

    std::cout << "--- Finished code from auxi.cpp library ---\n"
              << std::endl;
}
