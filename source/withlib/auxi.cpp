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
const char *SYM_g_const_string = "Hello from auxi.cpp!";

// KEPT: static globals have internal linkage. Each file gets its own copy.
static int SYM_g_internal_static = 200;

// ============================================================================
// 2. Functions with Different Linkages
// ============================================================================

// KEPT: inline functions can be defined identically in multiple files.
inline int SYM_inline_function() { return 5; }

// KEPT: static functions have internal linkage.
static void SYM_internal_static_function()
{
    std::cout << "Internal static function from auxi.cpp." << std::endl;
}

// KEPT & MODIFIED: Redefining a weak symbol is allowed. The linker will choose one.
__attribute__((weak)) void SYM_weak_function()
{
    std::cout << "Library's (weak) implementation of SYM_weak_function." << std::endl;
}

// ============================================================================
// 3. Classes and Virtual Functions
// ============================================================================

// KEPT: Class definitions can exist in multiple translation units.
class SYM_Base
{
public:
    SYM_Base() {}
    virtual ~SYM_Base() {}
    virtual void SYM_speak()
    {
        std::cout << "Base speaks (from auxi)." << std::endl;
    }
    void SYM_non_virtual_method()
    {
        std::cout << "Base non-virtual method (from auxi)." << std::endl;
    }
};

class SYM_Derived : public SYM_Base
{
public:
    // MODIFIED: 'extern' to link to the definition in main.cpp
    static int SYM_s_counter;

    SYM_Derived() { SYM_s_counter++; }
    ~SYM_Derived() { SYM_s_counter--; }
    void SYM_speak() override
    {
        std::cout << "Derived speaks (from auxi)." << std::endl;
    }
};
int SYM_Derived::SYM_s_counter = 88;

// ============================================================================
// 4. Templates (Functions and Classes)
// ============================================================================
namespace SYM_MyTemplates
{
    // KEPT: Template definitions can exist in multiple TUs.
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

// ============================================================================
// Library Entry Point
// ============================================================================
__attribute__((visibility("default"))) void SYM_run_auxi_code()
{
    std::cout << "\n--- Running code from auxi.cpp library ---" << std::endl;

    // Use globals (some local, some from main.cpp)
    std::cout << "Accessed global from main.cpp: " << SYM_g_initialized_global << std::endl;
    SYM_g_uninitialized_global = 2024; // Modify the variable in main.cpp

    // NEW: Instantiate a class polymorphically to force vtable emission in libauxi.so
    std::cout << "Creating polymorphic object in library: ";
    SYM_Base *b_lib = new SYM_Derived();
    b_lib->SYM_speak(); // This virtual call requires the vtable.
    delete b_lib;

    // Call the weak function (linker will decide which one to use)
    std::cout << "Calling weak function from auxi: ";
    SYM_weak_function();

    // Implicitly instantiate templates
    SYM_MyTemplates::SYM_Container<double> double_container;
    double_container.SYM_add_item(3.14);
    std::cout << "Double container (in auxi) size: " << double_container.SYM_get_size() << std::endl;
    std::cout << "--- Finished code from auxi.cpp ---" << std::endl;
}
