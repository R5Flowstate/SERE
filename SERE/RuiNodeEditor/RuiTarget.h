#pragma once
#include <ostream>
#include <string>

enum class RuiTarget_t {
	S21,
	S30,
};

inline const char* RuiTarget_Name(RuiTarget_t target) {
	return target == RuiTarget_t::S30 ? "s30" : "s21";
}

inline bool RuiTarget_Parse(const std::string& name, RuiTarget_t& out) {
	if (name == "s21" || name == "S21") { out = RuiTarget_t::S21; return true; }
	if (name == "s30" || name == "S30") { out = RuiTarget_t::S30; return true; }
	return false;
}

void RuiTarget_WriteHeaders(std::ostream& hdr, RuiTarget_t target);
